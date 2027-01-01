CORE = components/microduck_zero
CHECK_FLAGS = -std=c99 -pedantic-errors -Wall -Wextra -Werror -ffp-contract=off -fno-fast-math
ESP_CC ?= xtensa-esp32-elf-gcc

.PHONY: test-c esp32-object

test-c:
	mkdir -p .cache
	$(CC) $(CHECK_FLAGS) -O2 -I$(CORE) $(CORE)/zero.c $(CORE)/behavior.c $(CORE)/voice.c tests/test_zero.c -lm -o .cache/test_zero
	.cache/test_zero
	$(CC) $(CHECK_FLAGS) -O2 -I$(CORE) $(CORE)/duckvoice.c tests/test_duckvoice.c -lm -o .cache/test_duckvoice
	.cache/test_duckvoice

esp32-object:
	mkdir -p .cache
	$(ESP_CC) $(CHECK_FLAGS) -Os -fstack-usage -c $(CORE)/zero.c -o .cache/zero-esp32.o
	$(ESP_CC) $(CHECK_FLAGS) -Os -fstack-usage -c $(CORE)/behavior.c -o .cache/behavior-esp32.o
	$(ESP_CC) $(CHECK_FLAGS) -Os -fstack-usage -c $(CORE)/voice.c -o .cache/voice-esp32.o
	$(ESP_CC) $(CHECK_FLAGS) -Os -fstack-usage -c $(CORE)/duckvoice.c -o .cache/duckvoice-esp32.o

.PHONY: duckvoice-demo
duckvoice-demo: .cache/duckvoice_demo
	cd web/duckvoice && ../../.cache/duckvoice_demo

.cache/duckvoice_demo: examples/duckvoice_demo.c $(CORE)/duckvoice.c $(CORE)/duckvoice.h $(CORE)/english.h $(CORE)/qua_scores.h
	mkdir -p .cache
	$(CC) $(CHECK_FLAGS) -O2 -I$(CORE) $(CORE)/duckvoice.c examples/duckvoice_demo.c -lm -o $@

PYTHON ?= python3
.PHONY: demo check
demo:
	$(PYTHON) start.py

check: test-c
	node --test tests/*.test.js
	$(PYTHON) -m unittest discover -v
	$(PYTHON) -m lab.history_store verify
