#include "CoreDump.h"
#include "SystemMetrics.h"
#include <cstring>
#include <cstdio>
#include <ctime>
#include <execinfo.h>
#include <signal.h>
#include <unistd.h>
#include <sys/types.h>
#include <cstddef>   // ← AJOUTER
#include <cstdint>   // ← AJOUTER 
// Section No-Init pour survivre au reboot
static CoreDumpData _coreDumpData __attribute__((section(".no_init")));

// records the list of functions active at the time of the crash
static void SaveActiveCallStack() {
    void* callStack[MAX_STACK_SIZE];
    int frames = backtrace(callStack, MAX_STACK_SIZE);
    
    _coreDumpData.StackDepth = (frames < MAX_STACK_SIZE) ? frames : MAX_STACK_SIZE;
    
    for (int i = 0; i < _coreDumpData.StackDepth; ++i) {
        _coreDumpData.ActiveCallStack[i] = reinterpret_cast<INTEGER_TYPE>(callStack[i]);
    }
}

 
static void FormatTimestamp(time_t timestamp, char* buffer, size_t size) {
    struct tm* tm_info = localtime(&timestamp);
    strftime(buffer, size, "%Y-%m-%d %H:%M:%S", tm_info);
}

//automatic analysis
void CoreDumpAnalyze() {
    CrashAnalysis* analysis = &_coreDumpData.Analysis;
    
   
    switch (_coreDumpData.Type) {
        case SEGMENTATION_FAULT:
            strcpy(analysis->probable_cause, "Segmentation Fault - Invalid memory access");
            strcpy(analysis->severity, "CRITICAL");
            strcpy(analysis->recommendation, "Check pointer validation and array bounds");
            analysis->confidence_score = 85;
            break;
            
        case FAULT_EXCEPTION:
            strcpy(analysis->probable_cause, "Hardware Exception - Divide by zero or invalid instruction");
            strcpy(analysis->severity, "HIGH");
            strcpy(analysis->recommendation, "Validate input parameters and check for overflow");
            analysis->confidence_score = 80;
            break;
            
        case SOFTWARE_ASSERTION:
            strcpy(analysis->probable_cause, "Software Assertion - Logic error detected");
            strcpy(analysis->severity, "MEDIUM");
            strcpy(analysis->recommendation, "Review condition checks and input validation");
            analysis->confidence_score = 90;
            break;
            
        case ABORT_SIGNAL:
            strcpy(analysis->probable_cause, "Abort Signal - Program terminated abnormally");
            strcpy(analysis->severity, "HIGH");
            strcpy(analysis->recommendation, "Check for unhandled exceptions and resource leaks");
            analysis->confidence_score = 75;
            break;
            
        default:
            strcpy(analysis->probable_cause, "Unknown cause");
            strcpy(analysis->severity, "LOW");
            strcpy(analysis->recommendation, "Manual investigation required");
            analysis->confidence_score = 50;
            break;
    }
    
// If memory usage > 90% → suspect memory exhaustion
    if (_coreDumpData.Metrics.memory_used_kb > _coreDumpData.Metrics.memory_total_kb * 0.9) {
        strcat(analysis->probable_cause, " + Memory exhaustion suspected");
        analysis->confidence_score += 10;
    }
     
    // If CPU usage > 90% → suspect high CPU load
    if (_coreDumpData.Metrics.cpu_usage_percent > 90.0) {
        strcat(analysis->probable_cause, " + High CPU load at crash time");
        analysis->confidence_score += 5;
    }
}

//It takes all the crash data and exports it to a JSON file.
bool CoreDumpExportJSON(const char* filePath) {
    FILE* file = fopen(filePath, "w");
    if (!file) return false;
    
    fprintf(file, "{\n");
    fprintf(file, "  \"timestamp\": \"%s\",\n", _coreDumpData.DateTime);
    fprintf(file, "  \"unix_timestamp\": %ld,\n", _coreDumpData.Timestamp);
    fprintf(file, "  \"type\": %d,\n", _coreDumpData.Type);
    fprintf(file, "  \"file\": \"%s\",\n", _coreDumpData.FileName);
    fprintf(file, "  \"line\": %d,\n", _coreDumpData.LineNumber);
    fprintf(file, "  \"function\": \"%s\",\n", _coreDumpData.FunctionName);
    fprintf(file, "  \"process_id\": %d,\n", _coreDumpData.ProcessId);
    fprintf(file, "  \"thread_id\": %d,\n", _coreDumpData.ThreadId);
    fprintf(file, "  \"stack_depth\": %d,\n", _coreDumpData.StackDepth);
    
 
    fprintf(file, "  \"call_stack\": [\n");
    for (int i = 0; i < _coreDumpData.StackDepth; ++i) {
        fprintf(file, "    \"0x%lx\"%s\n", 
                (unsigned long)_coreDumpData.ActiveCallStack[i],
                (i < _coreDumpData.StackDepth - 1) ? "," : "");
    }
    fprintf(file, "  ],\n");
    
     
    fprintf(file, "  \"system_metrics\": {\n");
    fprintf(file, "    \"cpu_usage_percent\": %.2f,\n", _coreDumpData.Metrics.cpu_usage_percent);
    fprintf(file, "    \"memory_used_kb\": %lu,\n", _coreDumpData.Metrics.memory_used_kb);
    fprintf(file, "    \"memory_total_kb\": %lu,\n", _coreDumpData.Metrics.memory_total_kb);
    fprintf(file, "    \"thread_count\": %d,\n", _coreDumpData.Metrics.thread_count);
    fprintf(file, "    \"process_name\": \"%s\"\n", _coreDumpData.Metrics.process_name);
    fprintf(file, "  },\n");
 
    fprintf(file, "  \"analysis\": {\n");
    fprintf(file, "    \"probable_cause\": \"%s\",\n", _coreDumpData.Analysis.probable_cause);
    fprintf(file, "    \"severity\": \"%s\",\n", _coreDumpData.Analysis.severity);
    fprintf(file, "    \"recommendation\": \"%s\",\n", _coreDumpData.Analysis.recommendation);
    fprintf(file, "    \"confidence_score\": %d\n", _coreDumpData.Analysis.confidence_score);
    fprintf(file, "  }\n");
    fprintf(file, "}\n");
    
    fclose(file);
    return true;
}



void CoreDumpStore(INTEGER_TYPE* stackPointer, const char* fileName,
                   uint32_t lineNumber, uint32_t auxCode, FaultType type) {
   
    if (IsCoreDumpSaved()) return;
     
    _coreDumpData.Key = KEY_CORE_DUMP_STORED;
    _coreDumpData.NotKey = ~KEY_CORE_DUMP_STORED;
    _coreDumpData.SoftwareVersion = 1;
    _coreDumpData.AuxCode = auxCode;
    _coreDumpData.Type = type;
    
    
    _coreDumpData.Timestamp = time(NULL);
    FormatTimestamp(_coreDumpData.Timestamp, _coreDumpData.DateTime, 
                    sizeof(_coreDumpData.DateTime));
    
    // Location
    _coreDumpData.LineNumber = lineNumber;//= 25
    if (fileName != NULL) {
        strncpy(_coreDumpData.FileName, fileName, FILE_NAME_LEN - 1);
        _coreDumpData.FileName[FILE_NAME_LEN - 1] = 0;// = "main.cpp"
    }
    
    //Process/Thread Information
    _coreDumpData.ProcessId = getpid();
    _coreDumpData.ThreadId = gettid(); 
    
    // System metric capture
    CaptureSystemMetrics(&_coreDumpData.Metrics);
    
    // save Pile d'appels at the time of the crash
    SaveActiveCallStack();
    
    // Analyse automatique
    CoreDumpAnalyze();
    // ← NOUVEAU: Marquer comme valide APRÈS avoir rempli toutes les données
    _coreDumpData.IsValid = true;
   

}


bool IsCoreDumpSaved()
{
    if (_coreDumpData.Key == KEY_CORE_DUMP_STORED &&
        _coreDumpData.NotKey == ~KEY_CORE_DUMP_STORED)
        return true;
    else
        return false;
}

//returns the address of the _core DumpData structure → direct access to crash data.
CoreDumpData* CoreDumpGet() {
    return &_coreDumpData;
}

void CoreDumpReset() {
    memset(&_coreDumpData, 0, sizeof(CoreDumpData));  // ← Suffit !
}
// Section No-Init pour survivre au reboot
static CoreDumpData _coreDumpData __attribute__((section(".no_init")));



// Records the list of functions active at the time of the crash
static void SaveActiveCallStack() {
    void* callStack[MAX_STACK_SIZE];
    int frames = backtrace(callStack, MAX_STACK_SIZE);
    
    _coreDumpData.StackDepth = (frames < MAX_STACK_SIZE) ? frames : MAX_STACK_SIZE;
    
    for (int i = 0; i < _coreDumpData.StackDepth; ++i) {
        _coreDumpData.ActiveCallStack[i] = reinterpret_cast<INTEGER_TYPE>(callStack[i]);
    }
}

static void FormatTimestamp(time_t timestamp, char* buffer, size_t size) {
    struct tm* tm_info = localtime(&timestamp);
    strftime(buffer, size, "%Y-%m-%d %H:%M:%S", tm_info);
}

// Automatic analysis
void CoreDumpAnalyze() {
    CrashAnalysis* analysis = &_coreDumpData.Analysis;
    
    switch (_coreDumpData.Type) {
        case SEGMENTATION_FAULT:
            strcpy(analysis->probable_cause, "Segmentation Fault - Invalid memory access");
            strcpy(analysis->severity, "CRITICAL");
            strcpy(analysis->recommendation, "Check pointer validation and array bounds");
            analysis->confidence_score = 85;
            break;
            
        case FAULT_EXCEPTION:
            strcpy(analysis->probable_cause, "Hardware Exception - Divide by zero or invalid instruction");
            strcpy(analysis->severity, "HIGH");
            strcpy(analysis->recommendation, "Validate input parameters and check for overflow");
            analysis->confidence_score = 80;
            break;
            
        case SOFTWARE_ASSERTION:
            strcpy(analysis->probable_cause, "Software Assertion - Logic error detected");
            strcpy(analysis->severity, "MEDIUM");
            strcpy(analysis->recommendation, "Review condition checks and input validation");
            analysis->confidence_score = 90;
            break;
            
        case ABORT_SIGNAL:
            strcpy(analysis->probable_cause, "Abort Signal - Program terminated abnormally");
            strcpy(analysis->severity, "HIGH");
            strcpy(analysis->recommendation, "Check for unhandled exceptions and resource leaks");
            analysis->confidence_score = 75;
            break;
            
        default:
            strcpy(analysis->probable_cause, "Unknown cause");
            strcpy(analysis->severity, "LOW");
            strcpy(analysis->recommendation, "Manual investigation required");
            analysis->confidence_score = 50;
            break;
    }
    
    // If memory usage > 90% → suspect memory exhaustion
    if (_coreDumpData.Metrics.memory_total_kb > 0) {
        double mem_percent = (_coreDumpData.Metrics.memory_used_kb * 100.0) / _coreDumpData.Metrics.memory_total_kb;
        if (mem_percent > 90.0) {
            strcat(analysis->probable_cause, " + Memory exhaustion suspected");
            analysis->confidence_score += 10;
        }
    }
     
    // If CPU usage > 90% → suspect high CPU load
    if (_coreDumpData.Metrics.cpu_usage_percent > 90.0) {
        strcat(analysis->probable_cause, " + High CPU load at crash time");
        analysis->confidence_score += 5;
    }
}

// Exports all crash data to a JSON file
bool CoreDumpExportJSON(const char* filePath) {
    FILE* file = fopen(filePath, "w");
    if (!file) return false;
    
    fprintf(file, "{\n");
    fprintf(file, "  \"timestamp\": \"%s\",\n", _coreDumpData.DateTime);
    fprintf(file, "  \"unix_timestamp\": %ld,\n", _coreDumpData.Timestamp);
    fprintf(file, "  \"type\": %d,\n", _coreDumpData.Type);
    fprintf(file, "  \"file\": \"%s\",\n", _coreDumpData.FileName);
    fprintf(file, "  \"line\": %d,\n", _coreDumpData.LineNumber);
    fprintf(file, "  \"function\": \"%s\",\n", _coreDumpData.FunctionName);
    fprintf(file, "  \"process_id\": %d,\n", _coreDumpData.ProcessId);
    fprintf(file, "  \"thread_id\": %d,\n", _coreDumpData.ThreadId);
    fprintf(file, "  \"stack_depth\": %d,\n", _coreDumpData.StackDepth);
    
    fprintf(file, "  \"call_stack\": [\n");
    for (int i = 0; i < _coreDumpData.StackDepth; ++i) {
        fprintf(file, "    \"0x%lx\"%s\n", 
                (unsigned long)_coreDumpData.ActiveCallStack[i],
                (i < _coreDumpData.StackDepth - 1) ? "," : "");
    }
    fprintf(file, "  ],\n");
    
    fprintf(file, "  \"system_metrics\": {\n");
    fprintf(file, "    \"cpu_usage_percent\": %.2f,\n", _coreDumpData.Metrics.cpu_usage_percent);
    fprintf(file, "    \"memory_used_kb\": %lu,\n", _coreDumpData.Metrics.memory_used_kb);
    fprintf(file, "    \"memory_total_kb\": %lu,\n", _coreDumpData.Metrics.memory_total_kb);
    fprintf(file, "    \"thread_count\": %d,\n", _coreDumpData.Metrics.thread_count);
    fprintf(file, "    \"process_name\": \"%s\"\n", _coreDumpData.Metrics.process_name);
    fprintf(file, "  },\n");
 
    fprintf(file, "  \"analysis\": {\n");
    fprintf(file, "    \"probable_cause\": \"%s\",\n", _coreDumpData.Analysis.probable_cause);
    fprintf(file, "    \"severity\": \"%s\",\n", _coreDumpData.Analysis.severity);
    fprintf(file, "    \"recommendation\": \"%s\",\n", _coreDumpData.Analysis.recommendation);
    fprintf(file, "    \"confidence_score\": %d\n", _coreDumpData.Analysis.confidence_score);
    fprintf(file, "  }\n");
    fprintf(file, "}\n");
    
    fclose(file);
    return true;
}

// Save crash data
void CoreDumpStore(INTEGER_TYPE* stackPointer, const char* fileName,
                   uint32_t lineNumber, uint32_t auxCode, FaultType type) {
    if (IsCoreDumpSaved()) return;
     
    _coreDumpData.Key = KEY_CORE_DUMP_STORED;
    _coreDumpData.NotKey = ~KEY_CORE_DUMP_STORED;
    _coreDumpData.SoftwareVersion = 1;
    _coreDumpData.AuxCode = auxCode;
    _coreDumpData.Type = type;
    
    _coreDumpData.Timestamp = time(NULL);
    FormatTimestamp(_coreDumpData.Timestamp, _coreDumpData.DateTime, 
                    sizeof(_coreDumpData.DateTime));
    
    // Location
    _coreDumpData.LineNumber = lineNumber;
    if (fileName != NULL) {
        strncpy(_coreDumpData.FileName, fileName, FILE_NAME_LEN - 1);
        _coreDumpData.FileName[FILE_NAME_LEN - 1] = 0;
    }
    
    // Process/Thread Information
    _coreDumpData.ProcessId = getpid();
    _coreDumpData.ThreadId = gettid(); 
    
    // System metric capture
    CaptureSystemMetrics(&_coreDumpData.Metrics);
    
    // Save call stack at the time of the crash
    SaveActiveCallStack();
    
    // Automatic analysis
    CoreDumpAnalyze();
    
  
    _coreDumpData.IsValid = true;  // ← MUST BE LAST!
}

// Check if crash is saved - NEW robust validation
bool IsCoreDumpSaved() {
    // 1. Valid flag must be true
    if (!_coreDumpData.IsValid) {
        return false;
    }
    
    // 2. Timestamp must be non-zero
    if (_coreDumpData.Timestamp == 0) {
        return false;
    }
    
    // 3. Crash must not be too old (e.g., < 7 days)
    time_t now = time(NULL);
    time_t age = now - _coreDumpData.Timestamp;
    if (age > 7 * 24 * 3600) {  // 7 days in seconds
        return false;
    }
    
    // 4. Check data coherence
    if (_coreDumpData.StackDepth < 0 || 
        _coreDumpData.StackDepth > MAX_STACK_SIZE) {
        return false;
    }
    
    // 5. Optional: verify checksum (data integrity)
    #ifdef ENABLE_CHECKSUM
    if (_coreDumpData.DataChecksum != CalculateChecksum(&_coreDumpData)) {
        return false;  // Data corrupted
    }
    #endif
    
    // ✅ All checks passed → valid crash
    return true;
}

// Returns the address of the _coreDumpData structure → direct access to crash data
CoreDumpData* CoreDumpGet() {
    return &_coreDumpData;
}

// Reset crash data
void CoreDumpReset() {
    // ← 1. Invalidate BEFORE clearing (safety)
    _coreDumpData.IsValid = false;
    
    // ← 2. Clear data
    memset(&_coreDumpData, 0, sizeof(CoreDumpData));
}