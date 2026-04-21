cmake_minimum_required(VERSION 3.16)
project(knights_tour LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# --- Compiler flags ---
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

set(CMAKE_CXX_FLAGS_RELEASE "-O3 -DNDEBUG")
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    set(CMAKE_CXX_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE} -march=native")
endif()

# --- OpenMP ---
find_package(OpenMP)

# --- Static library ---
add_library(knights_tour_core STATIC
    src/knight_graph.cpp
    src/crossing_enum.cpp
    src/alpha.cpp
    src/cycle_check.cpp
    src/compose_kernel.cpp
    src/bucket_io.cpp
    src/checkpoint.cpp
    src/compose.cpp
)
target_include_directories(knights_tour_core PUBLIC include)
set_target_properties(knights_tour_core PROPERTIES POSITION_INDEPENDENT_CODE ON)
if(OpenMP_CXX_FOUND)
    target_link_libraries(knights_tour_core PUBLIC OpenMP::OpenMP_CXX)
endif()

# --- Standalone executable ---
add_executable(knights_tour src/main.cpp)
target_link_libraries(knights_tour PRIVATE knights_tour_core)

# --- pybind11 module (optional) ---
find_package(pybind11 QUIET)
if(pybind11_FOUND)
    pybind11_add_module(knights_tour_cxx pybind/bindings.cpp)
    target_link_libraries(knights_tour_cxx PRIVATE knights_tour_core)
    message(STATUS "pybind11 found -- building knights_tour_cxx Python module")
else()
    message(STATUS "pybind11 not found -- skipping Python module")
endif()
