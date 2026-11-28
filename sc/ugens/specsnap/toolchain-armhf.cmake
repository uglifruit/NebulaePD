# The module: Raspberry Pi 4 (Cortex-A72) running a 32-bit armv7 hard-float userland (Arch Linux ARM, glibc 2.35).
# Same compiler as Pearls: arm-linux-gnueabihf-g++ 13.3 (Ubuntu 24.04, WSL). The stock SC plugins carry the same
# attributes (Tag_CPU_arch v8, NEONv1, VFP args).
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR armv7l)
set(CMAKE_C_COMPILER arm-linux-gnueabihf-gcc)
set(CMAKE_CXX_COMPILER arm-linux-gnueabihf-g++)
set(ARCH_FLAGS "-mcpu=cortex-a72 -mfpu=neon-fp-armv8 -mfloat-abi=hard")
set(CMAKE_C_FLAGS_INIT "${ARCH_FLAGS}")
set(CMAKE_CXX_FLAGS_INIT "${ARCH_FLAGS}")
set(CMAKE_FIND_ROOT_PATH /usr/arm-linux-gnueabihf)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
