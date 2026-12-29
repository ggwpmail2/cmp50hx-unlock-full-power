# CMP 50HX Unlock Full Power

Полная разблокировка двух CMP 50HX 20 ГБ (TU102, `10de:1e09`) на Proxmox-хосте `192.168.1.131`:
SM/TPC через pre-OS `nv-uefi-unlocker` + патченный драйвер 610.43.03 с ReBAR 32G, PCIe Gen2 и P2P.

Проверено на живой системе 2026-12-29:

|                | сток           | разблокировано            |
| -------------- | -------------- | ------------------------- |
| GPU0 `03:00.0` | 56 SM / 28 TPC | **66 SM / 33 TPC**        |
| GPU1 `04:00.0` | 56 SM / 28 TPC | **68 SM / 34 TPC**        |
| Суммарно       | 112 SM         | **134 SM (+22, +19.6 %)** |

Дополнительно после efi-native драйвера: PCIe **Gen2 5 GT/s x16**, ReBAR **32G** на обеих картах,
**P2P** `0→1 = 1`, `1→0 = 1`, Xid/NVRM-ошибок нет.

## Бенчмарк: 56 SM, 66/68 SM и разгон

Gen2 x16, ReBAR 32G и P2P во всех сериях, каждый тест прогнан дважды. Прирост к 56 SM на 200 W.

|                                   | 66/68 SM, 200 W | 66/68 SM + разгон, 215 W |
| --------------------------------- | --------------- | ------------------------ |
| FP32 (matmul)                     | +12 %           | +26–27 % |
| FP16 (matmul)                     | +9–10 %         | +21–29 % |
| Prefill LLM, промпты от 2,4k      | +7–16 %         | +14–27 % |
| Генерация LLM                     | 0–13 %          | +6–25 % |
| Копирование VRAM                  | −1 %            | +8 % |
| PCIe, P2P                         | без изменений   | без изменений |

Разгон: ядро +200 МГц (андервольт), потолок 1905 МГц, память +1200.

Подробности, сырые логи и инфографика: [`benchmarks/2026-12-30-sm-unlock`](benchmarks/2026-12-30-sm-unlock/).

## Состав

- `efi/` — загрузчик `nv-uefi-unlocker` v2.3.0-rc6 (`BOOTX64.EFI`), payload-файлы TU10x,
  `tx.ini` (`tpc_unlock = all-off`, `chain_target = \EFI\proxmox\shimx64.efi`, `i_know_what_i_am_doing = 5`),
  `loader.log` последней успешной транзакции.
- `patches/efi-native/` — наши патчи для драйвера:
  - `no01-to-efi-native.patch` — итоговый diff относительно no01-варианта (применять к дереву no01 с патчами 02–08 + common);
  - `01-efi-native-gen2.patch` — только GSP-часть (требует часть 10 в `nv.c`, не накладывать поверх первого).
- `patches/upstream/` — исходные патчи `xrip/cmp50hx-unlock` (`01-cmp50-stockflow.patch` … `09-cmp50-mailbox-high-address.patch`),
  `common` и `build.sh` — для воспроизводимости сборки.
- `tuning/` — [профиль разгона](tuning/) 215 W: конфиг `cmp-tune`, служба автозапуска, установка и откат.
- `scripts/` — `check.sh` (проверка после загрузки), `switch.sh` (откат на no01), `build.sh`, `native.py`,
  `validate.sh`, `verify-source.py`, `modules.sha256`, `no01.sha256`.
- `logs/` — логи сборки/установки/проверки и вывод `check.sh` после тестовой загрузки.
- `efi.sha256` — контрольные суммы EFI-файлов.

Предсобранные модули ядра лежат в release-ассете `modules-efi-native-v1.tar.zst` (и на хосте в
`/root/cmp50-efi-native-v1/modules`, `/root/no01-modules`, `/root/stock610`, `/root/patched-modules-backup`).

## Как устроено

1. При загрузке UEFI-загрузчик `\EFI\NVUNLOCK\BOOTX64.EFI` (запись `Boot0003 NVUNLOCK`) ждёт 5 секунд
   (любая клавиша — отмена), применяет `tpc_unlock = all-off` к обеим картам и chainload-ит
   `\EFI\proxmox\shimx64.efi`. Транзакция volatile: после обычного ребута анлок пропадает.
2. Драйвер `610.43.03` с профилем efi-native (`CMP50_STOCKFLOW_EFI_V1`) видит `preos_hint=1`,
   не повторяет разблокировку, применяет раннюю Gen2-политику, ReBAR 32G и P2P.
3. `cmp50hx-gen2.service` доводит линк до 5 GT/s, если драйвер не успел.

## Включение

### На один ребут (рекомендуется; нужен доступ к хосту на случай зависания)

```bash
ssh -F /dev/null -i ~/.ssh/proxmox_ed25519 root@192.168.1.131 \
  'efibootmgr -n 0003 && systemctl reboot'
```

`BootNext` одноразовый: после загрузки сбрасывается сам, `BootOrder` остаётся `0000 proxmox` первым.
Если через 3–5 минут SSH не поднялся — выключить и включить кнопкой питания: дальше загрузится обычный Proxmox без анлока.

Проверка после возврата:

```bash
ssh -F /dev/null -i ~/.ssh/proxmox_ed25519 root@192.168.1.131 /root/cmp50-efi-native-v1/check.sh
```

Ожидается: SM 66/68, `P2P 0→1 = 1` и `1→0 = 1`, `Region 1: 32G`, `LnkSta: 5GT/s`, `LnkCap: 5GT/s`, `ADOPT_PASS`.

> **Внимание:** на нашей плате (X99, BIOS AMI 5.11) хост трижды обрывался без штатного завершения сразу после записи
> через `efibootmgr`. Запись при этом сохранялась, но несохранённые файлы терялись. Причина точно не доказана.
> Перед `efibootmgr` остановите сервисы и выполните `sync`.

### Автоматически при каждом ребуте

```bash
efibootmgr -o 0003,0000,0001,0002
```

Тогда загрузчик запускается на каждом старте (5 с отсчёт, любая клавиша — пропуск/отмена, затем chainload в Proxmox).
Отключить авто-режим: `efibootmgr -o 0000,0001,0002,0003 && systemctl reboot`.

## Выключение

- **Один раз / временно:** просто `systemctl reboot` без `efibootmgr -n 0003` (при `BootOrder` по умолчанию
  `0000,0001,0002,0003`). Карты вернутся к 56 SM, драйвер efi-native останется установлен.
- **Если включён авто-режим:** `efibootmgr -o 0000,0001,0002,0003 && systemctl reboot`.
- **Полностью убрать EFI-анлок с хоста:**
  ```bash
  efibootmgr -b 0003 -B
  rm -rf /boot/efi/EFI/NVUNLOCK /boot/efi/*.bin /boot/efi/tx.ini /boot/efi/loader.log
  ```
  (бэкап ESP до изменений — `/root/esp-backup-20261229-230959`).
- **Вернуть драйвер на no01 (без Gen2/efi-native):**
  ```bash
  cd /root/cmp50-efi-native-v1 && ./switch.sh rollback --check && ./switch.sh rollback && systemctl reboot
  ```
  Внимание: no01 ждёт EFI-анлок; для обычной загрузки без анлока используйте `BootNext` или старый
  полный патченный драйвер из `/root/patched-modules-backup/` (он сам делает разблокировку в ядре).

## Тесты в новой сессии

1. Загрузить хост через `efibootmgr -n 0003 && systemctl reboot`.
2. Запустить `/root/cmp50-efi-native-v1/check.sh` и посмотреть `/boot/efi/loader.log`.
3. Для бенчмарков (Strata/llama.cpp/vLLM) проверить, что лимит мощности 200 W и температура в норме;
   после любых rebind/restart `p102gen2.service` — `systemctl restart p102-power-limit.service`.
4. Перед тяжёлыми прогонами убедиться, что не запущены ComfyUI/LLM одновременно (RAM) и temp guard активен.
