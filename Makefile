# BoXZY build: datasheet PDF, user manual PDF and controller firmware.
#
#   make                 build everything (datasheet + manual + firmware)
#   make datasheet       build/boxzy-datasheet.pdf
#   make manual          build/boxzy-manual.pdf  (all docs/ chapters in one PDF)
#   make watch           rebuild the datasheet on save
#   make firmware        build/firmware/BoXZY.ino.hex   (HEATED_BED=1 for heated-bed machines)
#   make upload PORT=/dev/cu.usbmodemXXXX   flash the controller (main power OFF, USB on)
#   make test            run the tools' unit tests
#   make freecad-test    build the FreeCAD CAM test project and check its G-code
#                        (TOOL=3.1 end mill diameter in mm; TOOL=6.35 for the 1/4" bit)
#   make deps            install toolchain via Homebrew + Arduino AVR core
#   make docs-pull       pull upstream changes from mwasilew/boxzy into docs/
#   make clean

BUILD       := build
TYPST       ?= typst
PANDOC      ?= pandoc
ARDUINO_CLI ?= arduino-cli
FQBN        := arduino:avr:mega:cpu=atmega2560
HEATED_BED  ?= 0
# FreeCAD's headless command (macOS app bundle, else on PATH as freecadcmd)
FREECADCMD  ?= $(firstword $(wildcard /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd) freecadcmd)

DATASHEET     := $(BUILD)/boxzy-datasheet.pdf
DATASHEET_SRC := datasheet/datasheet.typ datasheet/specs.toml $(wildcard datasheet/assets/*)
# Manual chapter order (docs/<name>.md). Docs not listed here are left out.
MANUAL_CHAPTERS := \
  01_Boxzy_safe_use \
  Preparing_to_use_BoXZY \
  11_Un_boxing_your_Bozxy \
  Boxzy_parts_and_terminology \
  12_setting_up_your_Boxzy \
  13_using_your_Boxzy \
  3D_printing_guide \
  CNC_milling_with_Boxzy \
  CNC_Terminology \
  Setting_User_Home_for_Milling \
  End_Mills_and_Bits_for_Milling_with_BoXZY \
  Laser_etching_guide \
  Heated_Bed_Installation \
  Repetier_Server_setup \
  CNC_milling_with_Repetier_Server \
  CNC_milling_with_FreeCAD \
  Laser_cutting_with_Repetier_Server \
  Upgrading_firmware \
  Incorrect_ground_wiring
MANUAL        := $(BUILD)/boxzy-manual.pdf
MANUAL_DIR    := $(BUILD)/manual
MANUAL_FRAGS  := $(MANUAL_CHAPTERS:%=$(MANUAL_DIR)/%.typ)

FW_DIR        := firmware/BoXZY
FW_SRC        := $(wildcard $(FW_DIR)/*.cpp $(FW_DIR)/*.h $(FW_DIR)/*.ino)
FW_VARIANT    := $(if $(filter 1,$(HEATED_BED)),heated-bed,standard)
FW_BUILD      := $(BUILD)/firmware/$(FW_VARIANT)
FW_HEX        := $(FW_BUILD)/BoXZY.ino.hex


.PHONY: test freecad-test all datasheet manual watch watch-manual firmware upload deps docs-pull clean

all: datasheet manual firmware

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

# --- Manual -----------------------------------------------------------------------
manual: $(MANUAL)

# One Typst fragment per chapter; docs.lua fixes links, images and headings.
$(MANUAL_DIR)/%.typ: docs/%.md manual/docs.lua Makefile
	@mkdir -p $(@D)
	@echo "pandoc $< -> $@"
	@$(PANDOC) -f gfm -t typst --lua-filter manual/docs.lua \
	  -M chapters="$(MANUAL_CHAPTERS)" $< -o $@

$(MANUAL_DIR)/chapters.typ: Makefile
	@mkdir -p $(@D)
	@printf '#include "%s.typ"\n' $(MANUAL_CHAPTERS) > $@

$(MANUAL): manual/manual.typ manual/lib.typ $(MANUAL_DIR)/chapters.typ $(MANUAL_FRAGS) $(wildcard docs/images/*)
	$(TYPST) compile --root . $< $@
	@echo "==> $@"

watch-manual: $(MANUAL_DIR)/chapters.typ $(MANUAL_FRAGS)
	$(TYPST) watch --root . manual/manual.typ $(MANUAL)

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

# --- Tools -----------------------------------------------------------------------
test:
	cd tools && python3 test_boxzy_laser.py
	python3 tools/freecad/test_boxzy_post.py
	python3 tools/freecad/test_boxzy_gcode_check.py

# FreeCAD CAM test project: model + Job + boxzy post, then check the G-code.
FREECAD_TEST := $(BUILD)/freecad-test-plate
TOOL         ?= 3.1# end mill diameter, mm (6.35 = the 1/4" bit supplied with BoXZY)
freecad-test:
	BOXZY_OUT=$(abspath $(FREECAD_TEST)) BOXZY_TOOL_D=$(TOOL) $(FREECADCMD) examples/freecad-test-plate/build_test_plate.py
	python3 tools/freecad/boxzy_gcode_check.py --stock 100x80x6 $(FREECAD_TEST)/test_plate.gcode

# --- Housekeeping -------------------------------------------------------------------
deps:
	brew install typst pandoc arduino-cli
	$(ARDUINO_CLI) core update-index
	$(ARDUINO_CLI) core install arduino:avr

docs-pull:
	git subtree pull --prefix=docs docs-upstream master -m "Merge upstream mwasilew/boxzy into docs/"

clean:
	rm -rf $(BUILD)
