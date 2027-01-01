CORE := ../components/microduck_zero
BUILD := ../.cache/runtime
FLAGS := -std=c99 -pedantic-errors -O2 -Wall -Wextra -Werror -ffp-contract=off -fno-fast-math -I$(CORE)
CLIENT := main.c stock.c $(CORE)/duckvoice.c
MOTION := motion.c $(CORE)/zero.c $(CORE)/behavior.c
HEADERS := actions.h stock.h jsmn.h $(wildcard $(CORE)/*.h)
ZIG ?= zig
.PHONY: all test arm64
all: $(BUILD)/microduck-zero
$(BUILD):
	mkdir -p $@
$(BUILD)/microduck-zero: $(CLIENT) $(HEADERS) | $(BUILD)
	$(CC) $(FLAGS) $(CLIENT) -lm -o $@
arm64: | $(BUILD)
	$(ZIG) cc -target aarch64-linux-musl -static -s $(FLAGS) $(CLIENT) -lm -o $(BUILD)/microduck-zero-aarch64
$(BUILD)/client-test: $(CLIENT) $(HEADERS) | $(BUILD)
	$(CC) -DMZ_TEST $(FLAGS) $(CLIENT) -lm -o $@

$(BUILD)/bridge-test: bridge.rs bridge_test.rs $(MOTION) $(HEADERS) | $(BUILD)
	$(CC) $(FLAGS) -c motion.c -o $(BUILD)/motion.o
	$(CC) $(FLAGS) -c $(CORE)/zero.c -o $(BUILD)/zero.o
	$(CC) $(FLAGS) -c $(CORE)/behavior.c -o $(BUILD)/behavior.o
	ar rcs $(BUILD)/libmicroduck_zero.a $(BUILD)/motion.o $(BUILD)/zero.o $(BUILD)/behavior.o
	rustc --edition 2024 bridge_test.rs -L $(BUILD) -l static=microduck_zero -o $@

test: $(BUILD)/client-test $(BUILD)/bridge-test
	$(BUILD)/bridge-test $(BUILD)/test.sock
	python3 test_runtime.py
	python3 test_stock.py
