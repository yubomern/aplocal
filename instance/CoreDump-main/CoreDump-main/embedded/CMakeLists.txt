cmake_minimum_required(VERSION 3.10)
project(CoreDumpPFE VERSION 1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Compilation Debug avec symboles
set(CMAKE_CXX_FLAGS_DEBUG "-g -O0 -rdynamic")
set(CMAKE_CXX_FLAGS_RELEASE "-O2")

# Sources - liste explicite des fichiers
set(SOURCES
    CoreDump.cpp
    SystemMetrics.cpp
    main.cpp
    test_crash.cpp    # ← Nouveau fichier ajouté
)

# Exécutable
add_executable(CoreDumpApp ${SOURCES})

# Libraries Linux
target_link_libraries(CoreDumpApp PRIVATE pthread dl)

# Section No-Init pour persistance RAM
set_target_properties(CoreDumpApp PROPERTIES
    LINK_FLAGS "-Wl,--section-start=.no_init=0x60000000"
)