#ifndef _CORE_DUMP_H
#define _CORE_DUMP_H

#include "Options.h"
#include <stdint.h>
#include <time.h>

#define KEY_CORE_DUMP_STORED 0xDEADBEEF
#define FILE_NAME_LEN 256
//The program checks if the computer is 32-bit or 64-bit.
#if (SIZE_MAX == UINT32_MAX)//if the maximum size of an integer (size_t)→ use int32_t
#define INTEGER_TYPE int32_t
#elif (SIZE_MAX == UINT64_MAX)
#define INTEGER_TYPE int64_t
#else
#error "Unsupported platform"
#endif
//List of crash types
enum FaultType {
    FAULT_EXCEPTION = 0,
    SOFTWARE_ASSERTION = 1,
    SEGMENTATION_FAULT = 2,
    ABORT_SIGNAL = 3
};

// to save system metrics at the moment of the crash.
struct SystemMetrics {
    double cpu_usage_percent;     // CPU usage in percent
    uint64_t memory_used_kb;      // Memory used in KB
    uint64_t memory_total_kb;     // Total memory in KB
    int thread_count;             // Number of threads
    int process_id;               // Process ID (PID)
    char process_name[64];        // Process name
};
// ← NOUVEAU: Structure pour l'analyse automatique
struct CrashAnalysis {
    char probable_cause[128];//save cause of crash
    char severity[32];  //describes how serious the crash is: LOW, MEDIUM, HIGH, CRITICAL
    char recommendation[256]; // gives a suggestion  to fix the problem.
    int confidence_score;  //Confidence in the analysis 0-100
};


//contains ALL crash information
class CoreDumpData {
public:
    uint32_t Key;                 //champ  to verify that the crash dump is correct.
    uint32_t NotKey;              // Inverse key for safety
    
    uint32_t SoftwareVersion;     // Software version number
    uint32_t AuxCode;             // Extra code/info
    FaultType Type;               // Crash type
    
    time_t Timestamp;             // Crash time (raw)
    char DateTime[32];            // Crash time (formatted)
    
    uint32_t LineNumber;          // Line number of crash
    char FileName[FILE_NAME_LEN]; // File name of crash
    char FunctionName[128];       // Function name of crash
    
    INTEGER_TYPE ActiveCallStack[MAX_STACK_SIZE]; // Call stack addresses
    int StackDepth;               // Depth of call stack
    
    SystemMetrics Metrics;        // System metrics at crash
    CrashAnalysis Analysis;       // Automatic analysis
    
    int ThreadId;                 // Thread ID
    int ProcessId;     
    bool IsValid;                 // ← NOUVEAU: Flag explicite de validité
    uint32_t DataChecksum;        // ← NOUVEAU: CRC32 pour intégrité (optionnel)           // Process ID
};

// API functions
void CoreDumpStore(INTEGER_TYPE* stackPointer, const char* fileName,
                   uint32_t lineNumber, uint32_t auxCode, FaultType type); // Save crash
bool IsCoreDumpSaved();           // Check if crash is saved
CoreDumpData* CoreDumpGet();      // Get crash data
void CoreDumpReset();             // Reset crash data

// Export functions
bool CoreDumpExportJSON(const char* filePath); // Export crash data to JSON
bool CoreDumpExportCSV(const char* filePath);  // Export crash data to CSV
void CoreDumpAnalyze();                        // Run automatic analysis

#endif