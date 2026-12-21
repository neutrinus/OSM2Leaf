# Builds MapCardLock.exe (SH-4, Windows CE 5.0) with the CeGCC toolchain.
# LSD must point at a LeafSDTools checkout (build.sh pins and fetches it);
# its display, touch, flash and logger code is linked in unchanged.
LSD    ?= build/leafsdtools
CROSS  ?= sh4-mingw32ce-
BUILD  := build/sh4
OUT    := $(BUILD)/MapCardLock.exe
SRC    := $(LSD)/LeafSDTools
COMPAT := $(LSD)/compat

SRCS := MapCardLock.cpp \
  $(SRC)/Display.cpp $(SRC)/Flash.cpp $(SRC)/Logger.cpp $(SRC)/StdAfx.cpp \
  $(SRC)/Touch.cpp $(SRC)/Utils.cpp $(SRC)/FontFile.cpp $(SRC)/FontText.cpp \
  $(SRC)/GdisFont.cpp $(COMPAT)/cxx_stubs.cpp

CXX     := $(CROSS)g++
WINDRES := $(CROSS)windres
OBJDUMP := $(CROSS)objdump
DEFS    := -DSHx -DSH4 -D_SH4_ -DUNICODE -D_UNICODE -D_WIN32_WCE=0x500 -DWINCE -DNDEBUG
CXXFLAGS := -O2 -Wall -Wno-unused -fno-exceptions -fno-rtti \
            -include $(COMPAT)/cegcc.h $(DEFS) -I$(SRC) -I$(COMPAT)
LDFLAGS := -static-libgcc -s -Wl,--no-insert-timestamp
LDLIBS  := -lcommctrl -lceddk -lcoredll

OBJS := $(patsubst %.cpp,$(BUILD)/obj/%.o,$(notdir $(SRCS)))
RES  := $(BUILD)/obj/font.res.o
vpath %.cpp . $(SRC) $(COMPAT)

.PHONY: all check
all: $(OUT)

$(BUILD)/obj/%.o: %.cpp
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(RES): $(SRC)/LeafSDTools.rc
	@mkdir -p $(dir $@)
	$(WINDRES) -I$(SRC) $< -O coff -o $@

$(OUT): $(OBJS) $(RES)
	$(CXX) $(LDFLAGS) $^ -o $@ $(LDLIBS)

# Fails unless the EXE is an SH-4 CE image importing only unit DLLs.
check: $(OUT)
	@$(OBJDUMP) -f $(OUT) | grep -q pei-sh4-wince-little || { echo "not SH-4 CE"; exit 1; }
	@extra=$$($(OBJDUMP) -p $(OUT) | sed -n 's/.*DLL Name: //p' | grep -v -i -x -E '(coredll|ceddk|commctrl)(\.dll)?'); \
	  if [ -n "$$extra" ]; then echo "unexpected imports: $$extra"; exit 1; fi
	@$(OBJDUMP) -p $(OUT) | sed -n 's/.*DLL Name: /import: /p'
