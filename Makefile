# Cross-Platform Makefile for BMSBattery S-Series Controller Firmware (STM8S105)
# Compiler: SDCC (Small Device C Compiler)

.PHONY: all clean flash unlock

CC       := sdcc
PLATFORM := stm8
TARGET   := firmware

SRC_DIR  := src
INC_DIR  := include
STD_INC  := lib/StdPeriphLib/inc
STD_SRC  := lib/StdPeriphLib/src
BUILD    := build
OBJ_DIR  := $(BUILD)/obj

INCLUDES := -I$(INC_DIR) -I$(STD_INC) -I.
CFLAGS   := -m$(PLATFORM) --std-c99 --nolospre --out-fmt-ihx

APP_SRCS := \
	$(SRC_DIR)/ACAcommons.c \
	$(SRC_DIR)/ACAcontrollerState.c \
	$(SRC_DIR)/ACAeeprom.c \
	$(SRC_DIR)/ACAsetPoint.c \
	$(SRC_DIR)/BOdisplay.c \
	$(SRC_DIR)/PAS.c \
	$(SRC_DIR)/SPEED.c \
	$(SRC_DIR)/adc.c \
	$(SRC_DIR)/brake.c \
	$(SRC_DIR)/cruise_control.c \
	$(SRC_DIR)/display.c \
	$(SRC_DIR)/display_kingmeter.c \
	$(SRC_DIR)/gpio.c \
	$(SRC_DIR)/motor.c \
	$(SRC_DIR)/pwm.c \
	$(SRC_DIR)/timers.c \
	$(SRC_DIR)/uart.c

STD_SRCS := \
	$(STD_SRC)/stm8s_adc1.c \
	$(STD_SRC)/stm8s_clk.c \
	$(STD_SRC)/stm8s_exti.c \
	$(STD_SRC)/stm8s_flash.c \
	$(STD_SRC)/stm8s_gpio.c \
	$(STD_SRC)/stm8s_itc.c \
	$(STD_SRC)/stm8s_iwdg.c \
	$(STD_SRC)/stm8s_tim1.c \
	$(STD_SRC)/stm8s_tim2.c \
	$(STD_SRC)/stm8s_uart2.c

MAIN_SRC := $(SRC_DIR)/main.c
HEADERS  := $(wildcard $(INC_DIR)/*.h)

APP_OBJS := $(patsubst $(SRC_DIR)/%.c,$(OBJ_DIR)/%.rel,$(APP_SRCS))
STD_OBJS := $(patsubst $(STD_SRC)/%.c,$(OBJ_DIR)/%.rel,$(STD_SRCS))
ALL_OBJS := $(STD_OBJS) $(APP_OBJS)

ifeq ($(OS),Windows_NT)
	STVP ?= "C:/Program Files (x86)/STMicroelectronics/st_toolset/stvp/STVP_CmdLine.exe"
	MKDIR_P = mkdir -p
	RM_RF   = rm -rf
	CP      = cp
else
	MKDIR_P = mkdir -p
	RM_RF   = rm -rf
	CP      = cp
endif

all: $(BUILD)/$(TARGET).hex

$(OBJ_DIR):
	$(MKDIR_P) $(OBJ_DIR)

$(OBJ_DIR)/%.rel: $(SRC_DIR)/%.c $(HEADERS) | $(OBJ_DIR)
	$(CC) -c $(INCLUDES) $(CFLAGS) -o $@ $<

$(OBJ_DIR)/%.rel: $(STD_SRC)/%.c | $(OBJ_DIR)
	$(CC) -c $(INCLUDES) $(CFLAGS) -o $@ $<

$(BUILD)/$(TARGET).ihx: $(MAIN_SRC) $(ALL_OBJS) | $(OBJ_DIR)
	$(CC) $(INCLUDES) $(CFLAGS) -o $@ $(MAIN_SRC) $(ALL_OBJS)

$(BUILD)/$(TARGET).hex: $(BUILD)/$(TARGET).ihx
	$(CP) $< $@

flash: $(BUILD)/$(TARGET).hex
ifeq ($(OS),Windows_NT)
	$(STVP) -BoardName=ST-LINK -ProgMode=SWIM -Port=USB -Device=STM8S105x6 -FileProg=$(BUILD)/$(TARGET).hex -verbose -no_loop
else
	stm8flash -c stlinkv2 -p stm8s105?6 -w $(BUILD)/$(TARGET).hex
endif

unlock:
ifeq ($(OS),Windows_NT)
	$(STVP) -BoardName=ST-LINK -ProgMode=SWIM -Port=USB -Device=STM8S105x6 -FileOption=scripts/optionbytes.hex -verbose -no_loop
else
	stm8flash -c stlinkv2 -p stm8s105?6 -s opt -w scripts/optionbytes.hex
endif

clean:
	$(RM_RF) $(BUILD)
