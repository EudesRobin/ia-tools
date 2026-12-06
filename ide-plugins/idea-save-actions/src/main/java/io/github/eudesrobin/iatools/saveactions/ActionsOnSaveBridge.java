package io.github.eudesrobin.iatools.saveactions;

import com.intellij.ide.actionsOnSave.impl.ActionsOnSaveManager;
import com.intellij.openapi.editor.Document;
import com.intellij.openapi.project.Project;

/**
 * Accès au gestionnaire des Actions on Save de la plateforme.
 *
 * <p>{@code scheduleDocumentsProcessing} est déclarée {@code internal} en Kotlin : son nom
 * JVM, suffixé du nom du module, est public en bytecode et n'est atteignable que depuis
 * Java. C'est la méthode qu'appelle l'IDE lors d'un enregistrement explicite (Ctrl+S) :
 * elle applique, dans l'ordre de l'IDE, chaque Action on Save activée pour le
 * projet. À appeler sur l'EDT.</p>
 */
final class ActionsOnSaveBridge {
    private ActionsOnSaveBridge() {
    }

    static void schedule(Project project, Document[] documents) {
        ActionsOnSaveManager.Companion.getInstance(project)
                .scheduleDocumentsProcessing$intellij_platform_ide_impl(documents);
    }
}
