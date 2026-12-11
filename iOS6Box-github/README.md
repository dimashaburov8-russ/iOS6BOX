# iOS 6 Box

Приложение‑аппарат: прошивка лежит *внутри* приложения, а по нажатию кнопки
«Активировать iOS» запускается настоящий iOS 6 в эмуляторе **qemu-ios**.
Есть две оболочки: **Windows x86‑64** (GUI) и **Android без root** (Termux + VNC).

> ⚠️ **Читайте честно:** это не «одна кнопка и готово». Проект — каркас
> appliances: он идентифицирует вашу прошивку, готовит конфигурацию
> джейлбрейка и запускает эмулятор. Прошивку Apple, подготовленный образ
> устройства и Cydia вы предоставляете сами. Ничего из этого в репозитории нет.

## Что реально работает

| Возможность | Статус |
|---|---|
| Идентификация IPSW по SHA‑1 (iOS 6.0–6.1.3, iPhone 3GS/4, iPod touch 4G) | ✅ |
| Расшифровка IMG3 и kernelcache, публичные ключи из каталога | ✅ (код + тесты) |
| JB через boot‑args `amfi_allow_any_signature=1 cs_enforcement_disable=1` | ✅ |
| AppSync (установка IPA) — подготовка устройства | ✅ (в qemu-ios/FirmwareKit) |
| Windows GUI с кнопкой активации | ✅ |
| Android Termux (без root) + VNC | ✅ (скрипты) |
| Загрузка iOS 6 до рабочего стола | ✅ в qemu-ios (build 10B141 и др., статус `experimental`) |
| Установка Cydia из `.ipa` | ⚠️ требует ваш IPA + `ideviceinstaller` |
| Полная подготовка устройства на Windows | ❌ FirmwareKit — только macOS; подготовьте образ один раз на Mac |

## Автоматическая подготовка (Windows)

```bat
py -3 tools\bootstrap.py
py -3 tools\build_qemu.py
launchers\windows\Start-iOS6.bat
```

`bootstrap.py` скачивает каталог прошивок, IPSW iOS 6.1 (10B141), переносимый
MSYS2 и исходники qemu-ios и раскладывает их по папкам. `build_qemu.py`
собирает `qemu-system-arm.exe` и копирует его в `tools/qemu/`. Лог сборки —
`logs/build-qemu.log`.

**Остаётся вручную:** подготовить образ устройства один раз на macOS
(`firmwarekit create`, см. `devices/README.md`) — FirmwareKit не работает на
Windows. Готовую папку можно импортировать кнопкой **«Импорт образа»** в GUI.

## Быстрый старт (Windows, вручную)

1. Соберите qemu-ios — см. [`docs/BUILD-QEMU-WINDOWS.md`](docs/BUILD-QEMU-WINDOWS.md).
   Положите `qemu-system-arm.exe` в `tools/qemu/`.
2. Положите свой IPSW (например `iPhone2,1_6.1_10B141_Restore.ipsw`) в `firmware/`.
3. Дважды кликните `launchers/windows/Start-iOS6.bat`.
4. В окне нажмите **«Выбрать IPSW»** → **«Импорт образа»** →
   **«Активировать iOS»**.

Подготовка устройства выполняется `firmwarekit create` (macOS). Если вы уже
получили готовый bundle — положите его в `devices/<id>/` (там должны быть
`kboot.bin`, `nand/`, `nor.bin`).

CLI‑эквивалент:

```bat
py -3 -m ios6box list
py -3 -m ios6box identify firmware\iPhone2,1_6.1_10B141_Restore.ipsw
py -3 -m ios6box prepare firmware\iPhone2,1_6.1_10B141_Restore.ipsw
py -3 -m ios6box jailbreak n88ap-10B141 --cydia C:\path\Cydia.ipa
py -3 -m ios6box run n88ap-10B141
py -3 -m ios6box status
```

## Как это устроено

```
firmware/*.ipsw      → ваша прошивка (не в репозитории)
devices/<id>/        → подготовленный device bundle + jailbreak.json
ios6box/             → ядро: каталог, IMG3/LZSS, JB, QEMU, GUI
tools/qemu/          → собранный qemu-system-arm
launchers/           → Windows GUI, Android Termux
```

Подробности: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md),
[`docs/JAILBREAK.md`](docs/JAILBREAK.md), [`docs/LEGAL.md`](docs/LEGAL.md).

## Тесты

```bat
py -3 -m unittest discover -s tests -v
```

## Благодарности и право

Основа — [qemu-ios](https://github.com/samhenrigold/qemu-ios) и
[Light Touch](https://github.com/samhenrigold/LightTouchMac) (GPL‑2.0),
[aquynh/iVM](https://github.com/aquynh/iVM), projeto [hackiOS](https://github.com/topics/hackios).
Проект не связан с Apple. Прошивки Apple и Cydia не распространяются — см.
[`docs/LEGAL.md`](docs/LEGAL.md).
