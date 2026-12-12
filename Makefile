# BoXZY build: datasheet PDF and controller firmware.
#
#   make                 build everything (datasheet + firmware)
#   make datasheet       build/boxzy-datasheet.pdf
#   make watch           rebuild the datasheet on save
#   make firmware        build/firmware/BoXZY.ino.hex   (HEATED_BED=1 for heated-bed machines)
#   make upload PORT=/dev/cu.usbmodemXXXX   flash the controller (main power OFF, USB on)
#   make deps            install toolchain via Homebrew + Arduino AVR core
#   make docs-pull       pull upstream changes from mwasilew/boxzy into docs/
#   make clean

BUILD       := build
TYPST       ?= typst
ARDUINO_CLI ?= arduino-cli
FQBN        := arduino:avr:mega:cpu=atmega2560
HEATED_BED  ?= 0

DATASHEET     := $(BUILD)/boxzy-datasheet.pdf
DATASHEET_SRC := datasheet/datasheet.typ datasheet/specs.toml $(wildcard datasheet/assets/*)
FW_DIR        := firmware/BoXZY
FW_SRC        := $(wildcard $(FW_DIR)/*.cpp $(FW_DIR)/*.h $(FW_DIR)/*.ino)
FW_VARIANT    := $(if $(filter 1,$(HEATED_BED)),heated-bed,standard)
FW_BUILD      := $(BUILD)/firmware/$(FW_VARIANT)
FW_HEX        := $(FW_BUILD)/BoXZY.ino.hex

.PHONY: all datasheet watch firmware upload deps docs-pull clean

all: datasheet firmware

# --- Datasheet ----------------------------------------------------------------
datasheet: $(DATASHEET)

# The datasheet reads firmware/Configuration.h for its motion/laser values.
$(DATASHEET): $(DATASHEET_SRC) $(FW_DIR)/Configuration.h $(FW_DIR)/Repetier.h
	@mkdir -p $(@D)
	$(TYPST) compile --root . $< $@
	@echo "==> $@"

watch:
	@mkdir -p $(BUILD)
	$(TYPST) watch --root . datasheet/datasheet.typ $(DATASHEET)

# --- Firmware ---------------------------------------------------------------------
firmware: $(FW_HEX)

$(FW_HEX): $(FW_SRC) Makefile
	@mkdir -p $(FW_BUILD)
	$(ARDUINO_CLI) compile --fqbn $(FQBN) \
	  --build-path $(abspath $(FW_BUILD))/obj \
	  --output-dir $(abspath $(FW_BUILD)) \
	  --build-property "compiler.cpp.extra_flags=-DHAVE_HEATED_BED=$(HEATED_BED)" \
	  --warnings none $(FW_DIR)
	@echo "==> $@ ($(FW_VARIANT))"

upload: $(FW_HEX)
	@test -n "$(PORT)" || { echo "Set PORT, e.g. make upload PORT=/dev/cu.usbmodem1101 (see: arduino-cli board list)"; exit 1; }
	@echo "BoXZY main power must be OFF; USB connected. Uploading $(FW_VARIANT) build to $(PORT)..."
	$(ARDUINO_CLI) upload --fqbn $(FQBN) --port $(PORT) --input-dir $(abspath $(FW_BUILD))

# --- Housekeeping -------------------------------------------------------------------
deps:
	brew install typst arduino-cli
	$(ARDUINO_CLI) core update-index
	$(ARDUINO_CLI) core install arduino:avr

docs-pull:
	git subtree pull --prefix=docs docs-upstream master -m "Merge upstream mwasilew/boxzy into docs/"

clean:
	rm -rf $(BUILD)
