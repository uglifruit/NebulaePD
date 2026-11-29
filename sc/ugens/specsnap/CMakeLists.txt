# SpecSnap: SuperCollider 3.10.4 UGen (scsynth plugin API 3) + its SC-free core and tests.
# Built by tools/specsnap_build.sh (WSL): an armhf build for the module (toolchain-armhf.cmake) and a native one
# for the tests. SC_PATH = a SuperCollider 3.10.4 source tree (only include/ is used).
cmake_minimum_required(VERSION 3.10)
project(specsnap C CXX)

set(SC_PATH "" CACHE PATH "SuperCollider 3.10.4 source tree")
option(SPECSNAP_TESTS "build the core tests" ON)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
set(CMAKE_C_FLAGS_RELEASE "-O3 -DNDEBUG")
set(CMAKE_CXX_FLAGS_RELEASE "-O3 -DNDEBUG")
set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
# export only the plugin's entry points (load, api_version, server_type: SC_API_EXPORT); the vendored pffft stays
# private, so another plugin's or library's pffft can never bind to ours or ours to theirs
set(CMAKE_C_VISIBILITY_PRESET hidden)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)
# no C++ runtime in the plugin (the module's libstdc++ is older than the cross compiler's): no exceptions/RTTI,
# no std library; --as-needed drops libstdc++ from NEEDED. Reproducible: no build paths in the binary.
set(COMMON_FLAGS "-fno-math-errno -ffile-prefix-map=${CMAKE_SOURCE_DIR}=specsnap")
set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} ${COMMON_FLAGS}")
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} ${COMMON_FLAGS} -fno-exceptions -fno-rtti")

add_library(specsnap_core STATIC src/core/engine.cpp vendor/pffft/pffft.c vendor/pffft/pffft_common.c)
target_include_directories(specsnap_core PUBLIC src/core vendor/pffft)
set_property(TARGET specsnap_core PROPERTY POSITION_INDEPENDENT_CODE ON)
if(CMAKE_SYSTEM_PROCESSOR MATCHES "^arm")
  target_compile_definitions(specsnap_core PUBLIC PFFFT_ENABLE_NEON)
endif()

if(SC_PATH)
  add_library(SpecSnap MODULE src/plugin.cpp)
  target_include_directories(SpecSnap PRIVATE ${SC_PATH}/include/plugin_interface ${SC_PATH}/include/common)
  target_link_libraries(SpecSnap PRIVATE specsnap_core m)
  # SC 3.10's RTAlloc throws when the pool is full: the adapter catches it (plugin.cpp). This needs the C++ runtime
  # that libscsynth has already loaded (libstdc++.so.6, old CXXABI_1.3 symbols only; specsnap_build.sh checks
  # every needed symbol version against the module's own libraries)
  set_source_files_properties(src/plugin.cpp PROPERTIES COMPILE_OPTIONS "-fexceptions")
  set_target_properties(SpecSnap PROPERTIES PREFIX "" SUFFIX ".so" CXX_VISIBILITY_PRESET hidden
                        LINK_FLAGS "-Wl,--as-needed -Wl,--build-id=none")
endif()

if(SPECSNAP_TESTS)
  add_executable(test_core tests/test_core.cpp)
  target_link_libraries(test_core PRIVATE specsnap_core m)
endif()

if(SPECSNAP_TESTS)
  add_executable(snapfile tests/snapfile.cpp)
  target_link_libraries(snapfile PRIVATE specsnap_core m)
endif()
