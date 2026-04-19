#include "SystemMetrics.h"
#include <cstdio>
#include <cstring>
#include <unistd.h>
#include <sys/types.h>
//This function collects system metrics at the time of the crash
void CaptureSystemMetrics(SystemMetrics* metrics) {

    metrics->process_id = getpid();//returns the ID of the current process
    //Identify the current process:
    FILE* fp = fopen("/proc/self/comm", "r");//Open the file that contains the name of the process being read
    if (fp) {
        fgets(metrics->process_name, sizeof(metrics->process_name), fp);//Read the name of the process
        metrics->process_name[strcspn(metrics->process_name, "\n")] = 0;//strcspn:  Find the position of the character
        fclose(fp);
    } else {
        strcpy(metrics->process_name, "unknown");
    }
    
    //  : Usage CPU  
    //reads /proc/stat to calculate how much of the CPU is being used, 
    //and stores this figure in metrics->cpu_usage_percent.
    FILE* stat = fopen("/proc/stat", "r");
    if (stat) {
        unsigned long long user, nice, system, idle, iowait, irq, softirq;
        fscanf(stat, "cpu %llu %llu %llu %llu %llu %llu %llu",
               &user, &nice, &system, &idle, &iowait, &irq, &softirq);
        
        unsigned long long total = user + nice + system + idle + iowait + irq + softirq;
        unsigned long long idle_total = idle + iowait;
        
        //  
        metrics->cpu_usage_percent = 100.0 * (1.0 - (double)idle_total / total);
        fclose(stat);
    } else {
        metrics->cpu_usage_percent = 0.0;
    }
    
    //  Mémoire (via /proc/meminfo)
    FILE* meminfo = fopen("/proc/meminfo", "r");
    if (meminfo) {
        char line[256];
        uint64_t memTotal = 0, memFree = 0, memAvailable = 0;
        
        while (fgets(line, sizeof(line), meminfo)) {
            if (sscanf(line, "MemTotal: %lu kB", &memTotal) == 1) continue;
            if (sscanf(line, "MemFree: %lu kB", &memFree) == 1) continue;
            if (sscanf(line, "MemAvailable: %lu kB", &memAvailable) == 1) continue;
        }
        
        metrics->memory_total_kb = memTotal;
        metrics->memory_used_kb = memTotal - memAvailable;
        fclose(meminfo);
    }
    
    // : Nombre of threads (via /proc/self/status)
    FILE* status = fopen("/proc/self/status", "r");
    if (status) {
        char line[256];
        while (fgets(line, sizeof(line), status)) {
            if (sscanf(line, "Threads: %d", &metrics->thread_count) == 1) break;
        }
        fclose(status);
    } else {
        metrics->thread_count = 1;
    }
}