package io.github.eudesrobin.iatools.saveactions

import com.intellij.ide.actionsOnSave.impl.ActionsOnSaveFileDocumentManagerListener.ActionOnSave
import com.intellij.ide.actionsOnSave.impl.ActionsOnSaveFileDocumentManagerListener.DocumentUpdatingActionOnSave
import com.intellij.ide.actionsOnSave.impl.ActionsOnSaveManager
import com.intellij.mcpserver.McpToolset
import com.intellij.mcpserver.annotations.McpDescription
import com.intellij.mcpserver.annotations.McpTool
import com.intellij.openapi.application.EDT
import com.intellij.openapi.application.readAction
import com.intellij.openapi.application.writeIntentReadAction
import com.intellij.openapi.editor.Document
import com.intellij.openapi.extensions.ExtensionPointName
import com.intellij.openapi.fileEditor.FileDocumentManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.project.ProjectManager
import com.intellij.openapi.roots.ProjectFileIndex
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VfsUtil
import com.intellij.openapi.vfs.VirtualFile
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.nio.file.InvalidPathException
import java.nio.file.Path

// Point d'extension des Actions on Save, celui que parcourt l'IDE.
private val ACTION_ON_SAVE_EP = ExtensionPointName<ActionOnSave>("com.intellij.actionOnSave")

/**
 * Outils MCP qui appliquent les Actions on Save de l'IDE, utilisables par tout client du serveur MCP.
 *
 * Le projet vise est designe par le chemin du depot git, jamais deduit du seul
 * projet ouvert : un depot absent des projets ouverts de cette instance de l'IDE
 * n'est pas traite. Les reponses sont des objets JSON en texte.
 */
class SaveActionsToolset : McpToolset {

    @McpTool(name = "ia_tools_find_project", includeProjectPath = false)
    @McpDescription(
        description = "Indique si le depot git donne appartient a un projet ouvert dans cette " +
                "instance de l'IDE. Reponse JSON : status 'match' avec projectBasePath et " +
                "projectName, ou status 'project-not-open'. Sans effet sur l'IDE.",
    )
    suspend fun ia_tools_find_project(
        @McpDescription(description = "Chemin absolu de la racine du depot git.")
        repositoryPath: String,
    ): String {
        val project = matchProject(repositoryPath) ?: return json("status" to "project-not-open")
        return json(
            "status" to "match",
            "projectBasePath" to project.basePath,
            "projectName" to project.name,
        )
    }

    @McpTool(name = "ia_tools_run_actions_on_save", includeProjectPath = false)
    @McpDescription(
        description = "Applique aux fichiers donnes toutes les Actions on Save " +
                "activees dans le projet ouvert qui contient le depot, puis enregistre ces " +
                "fichiers. Reponse JSON : status 'ok' avec actions, modified et skipped, " +
                "status 'project-not-open', ou status 'error' avec message.",
    )
    suspend fun ia_tools_run_actions_on_save(
        @McpDescription(description = "Chemin absolu de la racine du depot git.")
        repositoryPath: String,
        @McpDescription(description = "Chemins absolus des fichiers a traiter.")
        files: List<String>,
    ): String {
        val project = matchProject(repositoryPath) ?: return json("status" to "project-not-open")
        return try {
            runActionsOnSave(project, files)
        } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            json("status" to "error", "message" to (e.message ?: e.javaClass.simpleName))
        }
    }

    private suspend fun runActionsOnSave(project: Project, files: List<String>): String {
        val actions = readAction {
            ACTION_ON_SAVE_EP.extensionList.filter { it.isEnabledForProject(project) }.map(::actionName)
        }
        // Fichiers ecrits hors de l'IDE : rafraichissement synchrone du VFS, pour
        // que les documents refletent le contenu du disque.
        val fs = LocalFileSystem.getInstance()
        val vFiles = files.mapNotNull { toPath(it)?.let(fs::refreshAndFindFileByNioFile) }
        if (vFiles.isNotEmpty()) VfsUtil.markDirtyAndRefresh(false, false, false, *vFiles.toTypedArray())

        val skipped = mutableListOf<String>()
        val docs = readAction {
            val index = ProjectFileIndex.getInstance(project)
            val fdm = FileDocumentManager.getInstance()
            vFiles.mapNotNull { file ->
                val doc = if (!file.isDirectory && index.isInContent(file)) fdm.getDocument(file) else null
                when {
                    doc == null -> {
                        skipped += file.path; null
                    }
                    // Modifications non enregistrees dans l'IDE : les enregistrer
                    // ecraserait la version ecrite sur le disque par l'agent.
                    fdm.isDocumentUnsaved(doc) -> {
                        skipped += file.path; null
                    }

                    else -> file to doc
                }
            }
        }
        val stamps = docs.associate { (_, doc) -> doc to doc.modificationStamp }
        if (actions.isEmpty() || docs.isEmpty()) {
            return json("status" to "ok", "actions" to actions, "modified" to emptyList<String>(), "skipped" to skipped)
        }

        val documents: Array<Document> = docs.map { it.second }.toTypedArray()
        withContext(Dispatchers.EDT) {
            writeIntentReadAction { ActionsOnSaveBridge.schedule(project, documents) }
        }
        ActionsOnSaveManager.getInstance(project).awaitPendingActions()
        withContext(Dispatchers.EDT) {
            writeIntentReadAction {
                val fdm = FileDocumentManager.getInstance()
                documents.filter(fdm::isDocumentUnsaved).forEach(fdm::saveDocument)
            }
        }
        val modified = docs.filter { (_, doc) -> doc.modificationStamp != stamps[doc] }.map { it.first.path }
        return json("status" to "ok", "actions" to actions, "modified" to modified, "skipped" to skipped)
    }

    private fun actionName(action: ActionOnSave): String =
        (action as? DocumentUpdatingActionOnSave)?.presentableName ?: action.javaClass.simpleName

    /**
     * Projet ouvert de cette instance qui contient le depot : celui dont le
     * dossier de base est le depot ou l'un de ses parents, ou dont le contenu
     * comprend la racine du depot ; le plus specifique l'emporte. Aucun repli
     * sur le seul projet ouvert.
     */
    private suspend fun matchProject(repositoryPath: String): Project? {
        val repo = toPath(repositoryPath) ?: return null
        val repoFile: VirtualFile? = LocalFileSystem.getInstance().findFileByNioFile(repo)
        var best: Project? = null
        var bestDepth = -1
        for (project in ProjectManager.getInstance().openProjects) {
            if (project.isDisposed || project.isDefault) continue
            val base = project.basePath?.let(::toPath) ?: continue
            val contains = repo.startsWith(base) || (repoFile != null && readAction {
                !project.isDisposed && ProjectFileIndex.getInstance(project).isInContent(repoFile)
            })
            if (contains && base.nameCount > bestDepth) {
                best = project
                bestDepth = base.nameCount
            }
        }
        return best
    }

    private fun toPath(path: String): Path? = try {
        Path.of(path).toAbsolutePath().normalize()
    } catch (_: InvalidPathException) {
        null
    }
}

// JSON minimal des reponses : chaines, null et listes de chaines.
private fun json(vararg pairs: Pair<String, Any?>): String =
    pairs.joinToString(",", "{", "}") { (k, v) -> "${quote(k)}:${value(v)}" }

private fun value(v: Any?): String = when (v) {
    null -> "null"
    is List<*> -> v.joinToString(",", "[", "]") { value(it) }
    else -> quote(v.toString())
}

private fun quote(s: String): String = buildString {
    append('"')
    for (c in s) {
        when {
            c == '"' -> append("\\\"")
            c == '\\' -> append("\\\\")
            c < ' ' -> append("\\u%04x".format(c.code))
            else -> append(c)
        }
    }
    append('"')
}
