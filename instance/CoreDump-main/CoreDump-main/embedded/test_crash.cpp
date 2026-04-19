#include "CoreDump.h"
#include <iostream>
#include <csignal>
#include <execinfo.h>
#include <unistd.h>

#include <cstdlib>  // ← AJOUTER pour abort()

// ← AJOUTER cette macro pour générer un SIGABRT
#define ASSERT() do { \
    std::cerr << "ASSERTION FAILED: " << __FILE__ << ":" << __LINE__ << std::endl; \
    raise(SIGABRT); \
} while(0)
#ifdef HARD_FAULT_TEST
static int val = 2, zero = 0, result;
#endif

// Gestionnaire de signal - appelé AUTOMATIQUEMENT quand un crash arrive
void SignalHandler(int signum) {
    FaultType type = FAULT_EXCEPTION;
    
    // Déterminer le type de crash selon le signal reçu
    switch (signum) {
        case SIGSEGV: type = SEGMENTATION_FAULT; break;  // Accès mémoire invalide
        case SIGABRT: type = ABORT_SIGNAL; break;        // Abort signal
        case SIGFPE:  type = FAULT_EXCEPTION; break;     // Exception matérielle
    }
    
    // Capturer la pile d'appels
    void* callStack[32];
    int frames = backtrace(callStack, 32);
    
    // Sauvegarder les données du crash
    CoreDumpStore((INTEGER_TYPE*)callStack[0], __FILE__, __LINE__, signum, type);
    
    // Exporter immédiatement en JSON et CSV
    CoreDumpExportJSON("/tmp/crash_dump.json");

    std::cout << "Crash captured! Signum: " << signum << std::endl;
    
    // Terminer le programme
    exit(1);
}
int Call3()
{
    unsigned int stackArr3[5] = { 0x33333333, 0x33333333, 0x33333333, 0x33333333, 0x33333333 };

#ifdef HARD_FAULT_TEST
    // Cause a divide by 0 exception
    result = val / zero;
#else
    // Cause a software fault
    ASSERT();
#endif

    return stackArr3[0];
}

int Call2()
{
    unsigned int stackArr2[5] = { 0x22222222, 0x22222222, 0x22222222, 0x22222222, 0x22222222 };
    Call3();
    return stackArr2[0];
}

//----------------------------------------------------------------------------
// Call1
//----------------------------------------------------------------------------
int Call1()
{
    unsigned int stackArr1[5] = { 0x11111111, 0x11111111, 0x11111111, 0x11111111, 0x11111111 };
    Call2();
    return stackArr1[0];
}

// Fonction utilitaire pour déclencher un crash de test
void TriggerTestCrash() {
    Call1();  // Chaîne d'appels : Call1 → Call2 → Call3 → CRASH
}