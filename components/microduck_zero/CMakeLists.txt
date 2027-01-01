idf_component_register(SRCS "zero.c" "behavior.c" "voice.c" "duckvoice.c" INCLUDE_DIRS ".")
target_compile_options(${COMPONENT_LIB} PRIVATE -std=c99 -ffp-contract=off -fno-fast-math)
