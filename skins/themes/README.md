# Ready-made themes (ZE0 2011-2012, QY7)

Twenty themes for the 2011-2012 unit, each with its own background, button
shape, colours and a boot animation that matches. Pick one and write it into
a copy of your card image:

```bash
python3 tools/theme_make.py list
python3 tools/theme_make.py apply sunset card.img \
    --factory-skn factory.skn --factory-anim factory-anim.001
```

`apply` first keeps the card's own skin and boot animation in the two files
named (when they do not exist yet), so run the first `apply` on a card that
still has the factory skin. To try another theme, run `apply` again with the
same two files. Back to factory:
`python3 tools/skin_recolour.py card.img --from-skn factory.skn --perm rgb --write`
and `python3 tools/opng.py card card.img --write factory-anim.001`.

Needs Python 3 with Pillow (10.1 or newer) and numpy. Nothing is stored here
but the previews: `tools/theme_make.py` draws every picture and every boot
frame from `tools/theme_defs.py` and the pictures of `skins/green-grid/`
(`theme_make.py build NAME -o DIR` writes them into a folder to look at or
edit).

**Status.** Every theme was written to an EU 2011 card and booted in the
emulator; the screens below are the emulator's (English, EU 2011 card on the
anonymous unit flash). The boot animations are shown from their 35 frames
with the unit's timing (5 s), followed by the MENU screen; in the emulator
every one of them played to its last frame. None of the twenty has been in a car
yet (the green grid theme has). Record:
[EXP H162](../../docs/experiments/EXP-2026-12-24-H162-theme-pack.md).

**What a theme changes and what it cannot.** The menu skin (background,
buttons, list rows, pop-up boxes, scroll buttons, icons, gauges; every other
factory picture is tinted to the theme's colours) and the boot animation.
The text colours are not pictures and stay: white labels, pale blue titles,
dark orange for the selected row. That is why every theme keeps dark buttons.
Map icons and the car mark stay as they are (see the main README for those).
After a theme, run the FM radio step (`rbds_eu_skin.py`) again if you use an
EU card in a US unit; for Polish menus pass the translated skin as
`--factory-skn` (main README, "Theme and Polish together").

The drawings are this project's own (GPL-3.0-or-later); icon shapes are from
Bootstrap Icons (MIT), as in the green grid theme.

| | | | | |
| --- | --- | --- | --- | --- |
| [Aurora](#aurora) | [Sunset](#sunset) | [Ocean](#ocean) | [Forest](#forest) | [Desert](#desert) |
| [Sakura](#sakura) | [Deco gold](#deco-gold) | [Carbon](#carbon) | [Alpine](#alpine) | [Cosmos](#cosmos) |
| [Blueprint](#blueprint) | [Pixel](#pixel) | [Walnut](#walnut) | [Vinyl](#vinyl) | [Neon city](#neon-city) |
| [Frost](#frost) | [Botanic](#botanic) | [Atlas](#atlas) | [Electric](#electric) | [Confetti](#confetti) |

![The MENU screen of the twenty themes](../../docs/img/readme/themes.png)

## Aurora

`aurora`: northern lights over dark hills. Buttons: rounded.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="aurora/boot.gif" width="210" alt="Aurora: boot animation"> | <img src="aurora/menu.png" width="210" alt="Aurora: MENU"> | <img src="aurora/zero-emission.png" width="210" alt="Aurora: Zero Emission menu"> | <img src="aurora/list.png" width="210" alt="Aurora: language list"> |

```bash
python3 tools/theme_make.py apply aurora card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Sunset

`sunset`: a striped sun, palms and a warm sea. Buttons: pill.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="sunset/boot.gif" width="210" alt="Sunset: boot animation"> | <img src="sunset/menu.png" width="210" alt="Sunset: MENU"> | <img src="sunset/zero-emission.png" width="210" alt="Sunset: Zero Emission menu"> | <img src="sunset/list.png" width="210" alt="Sunset: language list"> |

```bash
python3 tools/theme_make.py apply sunset card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Ocean

`ocean`: rolling waves and a small sailing boat. Buttons: rounded.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="ocean/boot.gif" width="210" alt="Ocean: boot animation"> | <img src="ocean/menu.png" width="210" alt="Ocean: MENU"> | <img src="ocean/zero-emission.png" width="210" alt="Ocean: Zero Emission menu"> | <img src="ocean/list.png" width="210" alt="Ocean: language list"> |

```bash
python3 tools/theme_make.py apply ocean card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Forest

`forest`: misty pine hills at dusk. Buttons: leaf (two round corners).

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="forest/boot.gif" width="210" alt="Forest: boot animation"> | <img src="forest/menu.png" width="210" alt="Forest: MENU"> | <img src="forest/zero-emission.png" width="210" alt="Forest: Zero Emission menu"> | <img src="forest/list.png" width="210" alt="Forest: language list"> |

```bash
python3 tools/theme_make.py apply forest card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Desert

`desert`: dunes, a low sun and cacti. Buttons: bevelled corners.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="desert/boot.gif" width="210" alt="Desert: boot animation"> | <img src="desert/menu.png" width="210" alt="Desert: MENU"> | <img src="desert/zero-emission.png" width="210" alt="Desert: Zero Emission menu"> | <img src="desert/list.png" width="210" alt="Desert: language list"> |

```bash
python3 tools/theme_make.py apply desert card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Sakura

`sakura`: cherry blossom and falling petals. Buttons: rounded.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="sakura/boot.gif" width="210" alt="Sakura: boot animation"> | <img src="sakura/menu.png" width="210" alt="Sakura: MENU"> | <img src="sakura/zero-emission.png" width="210" alt="Sakura: Zero Emission menu"> | <img src="sakura/list.png" width="210" alt="Sakura: language list"> |

```bash
python3 tools/theme_make.py apply sakura card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Deco gold

`deco`: black and gold, a 1920s sunburst. Buttons: ticket (notched corners).

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="deco/boot.gif" width="210" alt="Deco gold: boot animation"> | <img src="deco/menu.png" width="210" alt="Deco gold: MENU"> | <img src="deco/zero-emission.png" width="210" alt="Deco gold: Zero Emission menu"> | <img src="deco/list.png" width="210" alt="Deco gold: language list"> |

```bash
python3 tools/theme_make.py apply deco card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Carbon

`carbon`: carbon weave and red racing stripes. Buttons: slanted.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="carbon/boot.gif" width="210" alt="Carbon: boot animation"> | <img src="carbon/menu.png" width="210" alt="Carbon: MENU"> | <img src="carbon/zero-emission.png" width="210" alt="Carbon: Zero Emission menu"> | <img src="carbon/list.png" width="210" alt="Carbon: language list"> |

```bash
python3 tools/theme_make.py apply carbon card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Alpine

`alpine`: snowy peaks at dawn. Buttons: tab (round top).

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="alpine/boot.gif" width="210" alt="Alpine: boot animation"> | <img src="alpine/menu.png" width="210" alt="Alpine: MENU"> | <img src="alpine/zero-emission.png" width="210" alt="Alpine: Zero Emission menu"> | <img src="alpine/list.png" width="210" alt="Alpine: language list"> |

```bash
python3 tools/theme_make.py apply alpine card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Cosmos

`cosmos`: stars, a ringed planet and a rocket. Buttons: pointed ends.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="cosmos/boot.gif" width="210" alt="Cosmos: boot animation"> | <img src="cosmos/menu.png" width="210" alt="Cosmos: MENU"> | <img src="cosmos/zero-emission.png" width="210" alt="Cosmos: Zero Emission menu"> | <img src="cosmos/list.png" width="210" alt="Cosmos: language list"> |

```bash
python3 tools/theme_make.py apply cosmos card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Blueprint

`blueprint`: a technical drawing of a hatchback. Buttons: square, double frame.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="blueprint/boot.gif" width="210" alt="Blueprint: boot animation"> | <img src="blueprint/menu.png" width="210" alt="Blueprint: MENU"> | <img src="blueprint/zero-emission.png" width="210" alt="Blueprint: Zero Emission menu"> | <img src="blueprint/list.png" width="210" alt="Blueprint: language list"> |

```bash
python3 tools/theme_make.py apply blueprint card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Pixel

`pixel`: an 8-bit night drive. Buttons: stepped pixel corners.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="pixel/boot.gif" width="210" alt="Pixel: boot animation"> | <img src="pixel/menu.png" width="210" alt="Pixel: MENU"> | <img src="pixel/zero-emission.png" width="210" alt="Pixel: Zero Emission menu"> | <img src="pixel/list.png" width="210" alt="Pixel: language list"> |

```bash
python3 tools/theme_make.py apply pixel card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Walnut

`walnut`: wood grain and brass dials. Buttons: rounded.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="walnut/boot.gif" width="210" alt="Walnut: boot animation"> | <img src="walnut/menu.png" width="210" alt="Walnut: MENU"> | <img src="walnut/zero-emission.png" width="210" alt="Walnut: Zero Emission menu"> | <img src="walnut/list.png" width="210" alt="Walnut: language list"> |

```bash
python3 tools/theme_make.py apply walnut card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Vinyl

`vinyl`: a spinning record and an equaliser. Buttons: pill.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="vinyl/boot.gif" width="210" alt="Vinyl: boot animation"> | <img src="vinyl/menu.png" width="210" alt="Vinyl: MENU"> | <img src="vinyl/zero-emission.png" width="210" alt="Vinyl: Zero Emission menu"> | <img src="vinyl/list.png" width="210" alt="Vinyl: language list"> |

```bash
python3 tools/theme_make.py apply vinyl card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Neon city

`neon`: a skyline at night in pink and cyan. Buttons: cut corners.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="neon/boot.gif" width="210" alt="Neon city: boot animation"> | <img src="neon/menu.png" width="210" alt="Neon city: MENU"> | <img src="neon/zero-emission.png" width="210" alt="Neon city: Zero Emission menu"> | <img src="neon/list.png" width="210" alt="Neon city: language list"> |

```bash
python3 tools/theme_make.py apply neon card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Frost

`frost`: snow crystals and a quiet snowfall. Buttons: bevelled corners.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="frost/boot.gif" width="210" alt="Frost: boot animation"> | <img src="frost/menu.png" width="210" alt="Frost: MENU"> | <img src="frost/zero-emission.png" width="210" alt="Frost: Zero Emission menu"> | <img src="frost/list.png" width="210" alt="Frost: language list"> |

```bash
python3 tools/theme_make.py apply frost card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Botanic

`botanic`: big tropical leaves and a coral flower. Buttons: leaf (two round corners).

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="botanic/boot.gif" width="210" alt="Botanic: boot animation"> | <img src="botanic/menu.png" width="210" alt="Botanic: MENU"> | <img src="botanic/zero-emission.png" width="210" alt="Botanic: Zero Emission menu"> | <img src="botanic/list.png" width="210" alt="Botanic: language list"> |

```bash
python3 tools/theme_make.py apply botanic card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Atlas

`atlas`: an old map: contour lines and a compass. Buttons: ticket (notched corners).

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="atlas/boot.gif" width="210" alt="Atlas: boot animation"> | <img src="atlas/menu.png" width="210" alt="Atlas: MENU"> | <img src="atlas/zero-emission.png" width="210" alt="Atlas: Zero Emission menu"> | <img src="atlas/list.png" width="210" alt="Atlas: language list"> |

```bash
python3 tools/theme_make.py apply atlas card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Electric

`electric`: circuit traces and a charging battery. Buttons: bevelled corners.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="electric/boot.gif" width="210" alt="Electric: boot animation"> | <img src="electric/menu.png" width="210" alt="Electric: MENU"> | <img src="electric/zero-emission.png" width="210" alt="Electric: Zero Emission menu"> | <img src="electric/list.png" width="210" alt="Electric: language list"> |

```bash
python3 tools/theme_make.py apply electric card.img --factory-skn factory.skn --factory-anim factory-anim.001
```

## Confetti

`confetti`: a party in six colours. Buttons: rounded.

| Boot animation, then MENU | MENU | Zero Emission menu | A list |
| --- | --- | --- | --- |
| <img src="confetti/boot.gif" width="210" alt="Confetti: boot animation"> | <img src="confetti/menu.png" width="210" alt="Confetti: MENU"> | <img src="confetti/zero-emission.png" width="210" alt="Confetti: Zero Emission menu"> | <img src="confetti/list.png" width="210" alt="Confetti: language list"> |

```bash
python3 tools/theme_make.py apply confetti card.img --factory-skn factory.skn --factory-anim factory-anim.001
```
