# Профиль разгона для 2× CMP 50HX (66/68 SM)

| Параметр | Значение |
|---|---|
| Лимит мощности | 215 W (заводской максимум 225 W) |
| Ядро | сдвиг кривой V/F +200 МГц (андервольт), потолок 1905 МГц |
| Память | +1200, то есть 7600 вместо 7000 МГц |

К 56 SM на 200 W вместе с анлоком: prefill +14–27 %, генерация +6–25 %. Замеры: [`benchmarks/2026-12-30-sm-unlock`](../benchmarks/2026-12-30-sm-unlock/).

## Файлы

- `sm68oc215.conf` — профиль для `cmp-tune` из [xrip/cmp50hx-unlock](https://github.com/xrip/cmp50hx-unlock).
- `cmp50-oc.service` — применяет профиль при загрузке. `p102-power-limit.service` в `After=` и `PartOf=` есть только на нашем хосте: он ставит 200 W, профиль применяется после него. На другой системе эти упоминания можно убрать.

## Установка

Нужен `cmp-tune` в `/usr/local/bin`. Профиль добавляется в конец конфига один раз.

```bash
cp -a /etc/cmp-tune.conf /etc/cmp-tune.conf.bak
cat sm68oc215.conf >> /etc/cmp-tune.conf
cmp-tune show sm68oc215
install -m 0644 cmp50-oc.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now cmp50-oc
cmp-tune status
```

Отключить и вернуть заводские частоты с лимитом 200 W: `systemctl disable --now cmp50-oc`.

## Стабильность

- Сверка результатов бит в бит (`benchmarks/2026-12-30-sm-unlock/scripts/octest.py`): около 2 минут на карту на 66/68 SM при 225 W, ошибок и Xid нет.
- Длительной проверки пока не было. Другие экземпляры карт могут не взять эти частоты.
- При ошибках сначала снизить `mem_offset` до 900, затем `core_offset` до 150.
