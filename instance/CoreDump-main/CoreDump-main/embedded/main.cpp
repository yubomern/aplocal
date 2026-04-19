#include "CoreDump.h"
#include <iostream>
#include <csignal>
#include <cstring>

// Déclaration des fonctions externes (définies dans test_crash.cpp)
extern void SignalHandler(int signum);
extern void TriggerTestCrash();

int main(int argc, char* argv[]) {
    // Installer les gestionnaires de signaux (parachutes)
    signal(SIGSEGV, SignalHandler);
    signal(SIGABRT, SignalHandler);
    signal(SIGFPE, SignalHandler);
    
    // Vérifier si un crash précédent est enregistré en RAM
    if (IsCoreDumpSaved()) {
        // ✅ Un crash est survenu avant ce démarrage
        CoreDumpData* dump = CoreDumpGet();
        
        std::cout << "\n=== 🚨 CRASH PRÉCÉDENT DÉTECTÉ ===" << std::endl;
        std::cout << "Date: " << dump->DateTime << std::endl;
        std::cout << "Fichier: " << dump->FileName << ":" << dump->LineNumber << std::endl;
        std::cout << "Fonction: " << dump->FunctionName << std::endl;
        std::cout << "Cause probable: " << dump->Analysis.probable_cause << std::endl;
        std::cout << "Sévérité: " << dump->Analysis.severity << std::endl;
        std::cout << "Confiance: " << dump->Analysis.confidence_score << "%" << std::endl;
        std::cout << "=====================================\n" << std::endl;
        
        // Exporter vers un emplacement permanent pour analyse
        CoreDumpExportJSON("/var/log/crash_dump.json");
        
        // Réinitialiser pour le prochain crash
        CoreDumpReset();
    }
    else {
        // ✅ Démarrage normal, aucun crash précédent
        std::cout << "Application démarrée normalement..." << std::endl;
        
        // Mode TEST : crash volontaire uniquement si argument --test est passé
        if (argc > 1 && std::strcmp(argv[1], "--test") == 0) {
            std::cout << "⚠️  Mode TEST activé - Crash volontaire dans 2 secondes..." << std::endl;
            std::cout << "💡 Pour un démarrage normal, lancez sans l'argument --test\n" << std::endl;
            sleep(2);
            TriggerTestCrash();  // ← Déclenche le crash (ne retourne jamais)
        }
    }
    
    // Boucle principale de l'application (remplacez par votre vraie logique)
    std::cout << "🔄 Application en cours d'exécution (Ctrl+C pour quitter)..." << std::endl;
    
    // Simulation d'une application qui tourne
    // Dans un vrai projet, remplacez ceci par votre logique métier
    while (true) {
        sleep(1);
        // Ici vous pourriez :
        // - Traiter des données
        // - Répondre à des requêtes
        // - Surveiller des capteurs
        // - etc.
    }
    
    return 0;  // Jamais atteint à cause de la boucle infinie
}