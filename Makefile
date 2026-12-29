CC := arm-none-eabi-gcc
CFLAGS := -DGBA -Ibuild -Isource -std=gnu11 -O2 -Wall -Wextra -mcpu=arm7tdmi -mthumb -mthumb-interwork -ffreestanding -fno-strict-aliasing -fno-builtin -fno-tree-loop-distribute-patterns
OUT := dist/elektronika-im.gba
OBJ := build/crt0.o build/main.o build/sm5a.o build/assets.o
$(OUT): $(OBJ) gba.ld
	@mkdir -p dist
	$(CC) -mcpu=arm7tdmi -mthumb -nostdlib -nostartfiles -T gba.ld -Wl,-Map,build/rom.map $(OBJ) -lgcc -o build/rom.elf
	arm-none-eabi-objcopy -O binary build/rom.elf $(OUT)
	python3 tools/gbafix.py $(OUT) ELEKTRONIKA EIMR
	arm-none-eabi-size build/rom.elf
build/%.o: source/%.c source/sm5a.h build/assets.h build/strings.h
	$(CC) $(CFLAGS) -c $< -o $@
build/assets.o: build/assets.c
	$(CC) $(CFLAGS) -c $< -o $@
build/crt0.o: source/crt0.s
	$(CC) -mcpu=arm7tdmi -c $< -o $@
