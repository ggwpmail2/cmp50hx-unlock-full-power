import json, random, sys, time, urllib.request
port, model, run, sizes = sys.argv[1], sys.argv[2], int(sys.argv[3]), [int(s) for s in sys.argv[4].split(",")]
W = ("система модель токен память кэш карта слой эксперт запрос ответ сервер порт "
     "файл поток данные задача проект встреча решение вопрос очередь контекст").split()
def ask(name, prompt, n):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": n,
            "temperature": 0, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False}}
    q = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                               {"Content-Type": "application/json", "Authorization": "Bearer x"})
    t0 = time.time(); first = last = None; usage = {}; tm = None; text = ""
    try:
        with urllib.request.urlopen(q, timeout=1500) as r:
            for raw in r:
                l = raw.decode("utf-8", "replace").strip()
                if not l.startswith("data: ") or l == "data: [DONE]":
                    continue
                j = json.loads(l[6:])
                usage = j.get("usage") or usage
                tm = j.get("timings") or tm
                for c in j.get("choices") or []:
                    d = c.get("delta") or {}
                    s = d.get("content") or d.get("reasoning_content") or d.get("reasoning")
                    if s:
                        text += s; last = time.time(); first = first or last
    except Exception as e:
        print(json.dumps({"name": name, "run": run, "error": repr(e)}), flush=True); return
    pt, ct = usage.get("prompt_tokens"), usage.get("completion_tokens")
    row = {"name": name, "run": run, "prompt": pt, "gen": ct, "ttft": round((first or time.time()) - t0, 2)}
    if pt and first: row["pp"] = round(pt / (first - t0), 1)
    if ct and ct > 1 and last > first: row["tg"] = round((ct - 1) / (last - first), 1)
    row["timings"] = tm; row["text"] = text[:120]
    print(json.dumps(row, ensure_ascii=False), flush=True)
ask("warm", "Ответь одним словом: готово?", 8)
ask("short", f"Вариант {run}. Объясни подробно, как устроена MoE-модель, на русском. Минимум 400 слов.", 256)
for s in sizes:
    r = random.Random(s * 10 + run)
    ask(f"ctx{s}", " ".join(r.choice(W) for _ in range(s)) + "\n\nОтветь на русском подробно: о чём этот текст? Минимум 200 слов.", 256)
