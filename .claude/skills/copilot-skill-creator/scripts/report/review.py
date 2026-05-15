"""Interactive eval-set review page generator."""

import html
import json


def generate_eval_review_html(eval_set: list[dict], skill_name: str = "") -> str:
    """Generate an interactive review page for a stage-1 eval set.

    Renders a single flat list of ALL prompts, each with a toggle switch
    indicating whether it should trigger the skill.  A Download button exports
    the current state as eval-set.json so the user can hand the path back to
    desc_prepare via stdin.
    """
    title_prefix = html.escape(skill_name + " — ") if skill_name else ""
    # Embed JSON as a JS literal inside <script>. ensure_ascii avoids encoding issues;
    # replace </ to prevent closing the script tag prematurely.
    eval_json_literal = json.dumps(eval_set, ensure_ascii=True).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{title_prefix}Eval Set Review</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@500;600&family=Lora:wght@400;500&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      font-family: 'Lora', Georgia, serif;
      max-width: 900px;
      margin: 0 auto;
      padding: 24px 20px 48px;
      background: #faf9f5;
      color: #141413;
    }}
    h1 {{ font-family: 'Poppins', sans-serif; margin-bottom: 4px; }}
    .explainer {{
      background: white;
      border: 1px solid #e8e6dc;
      border-radius: 6px;
      padding: 14px 16px;
      margin-bottom: 24px;
      font-size: 0.875rem;
      color: #6b6a62;
      line-height: 1.6;
    }}
    .summary {{
      display: flex;
      gap: 16px;
      margin-bottom: 16px;
      font-family: 'Poppins', sans-serif;
      font-size: 0.82rem;
    }}
    .summary-badge {{
      padding: 4px 12px;
      border-radius: 12px;
      font-weight: 600;
    }}
    .summary-trigger {{ background: #f0f5ea; color: #4a6830; }}
    .summary-no-trigger {{ background: #fceaea; color: #8b2020; }}
    .prompt-list {{
      list-style: none;
      margin: 0;
      padding: 0;
      background: white;
      border: 1px solid #e8e6dc;
      border-radius: 8px;
      overflow: hidden;
    }}
    .prompt-item {{
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px 16px;
      border-bottom: 1px solid #f0ede4;
      font-size: 0.875rem;
      line-height: 1.5;
      transition: background .15s;
    }}
    .prompt-item:last-child {{ border-bottom: none; }}
    .prompt-item:hover {{ background: #faf8f2; }}
    .prompt-item.is-trigger {{ border-left: 3px solid #9dc06d; }}
    .prompt-item.is-no-trigger {{ border-left: 3px solid #e08080; }}
    .prompt-index {{
      flex-shrink: 0;
      font-family: 'Poppins', sans-serif;
      font-size: 0.72rem;
      color: #b0aea5;
      width: 22px;
      text-align: right;
    }}
    .prompt-text {{ flex: 1; }}
    /* Toggle switch */
    .toggle-wrap {{
      flex-shrink: 0;
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .toggle-label {{
      font-size: 0.7rem;
      color: #b0aea5;
      white-space: nowrap;
      font-family: 'Poppins', sans-serif;
      min-width: 52px;
      text-align: right;
    }}
    .toggle-label.on {{ color: #4a6830; }}
    .toggle-label.off {{ color: #8b2020; }}
    .switch {{
      position: relative;
      display: inline-block;
      width: 38px;
      height: 20px;
      cursor: pointer;
    }}
    .switch input {{ opacity: 0; width: 0; height: 0; }}
    .slider {{
      position: absolute;
      inset: 0;
      background: #e08080;
      border-radius: 20px;
      transition: background .2s;
    }}
    .slider::before {{
      content: "";
      position: absolute;
      width: 14px;
      height: 14px;
      left: 3px;
      bottom: 3px;
      background: white;
      border-radius: 50%;
      transition: transform .2s;
    }}
    .switch input:checked + .slider {{ background: #9dc06d; }}
    .switch input:checked + .slider::before {{ transform: translateX(18px); }}
    .actions {{
      margin-top: 28px;
      display: flex;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
    }}
    .btn {{
      font-family: 'Poppins', sans-serif;
      font-size: 0.875rem;
      font-weight: 600;
      padding: 9px 20px;
      border-radius: 6px;
      border: none;
      cursor: pointer;
      transition: opacity .15s;
    }}
    .btn:hover {{ opacity: .85; }}
    .btn-primary {{ background: #141413; color: #faf9f5; }}
    .btn-secondary {{ background: white; color: #141413; border: 1px solid #ccc; }}
    .save-note {{
      font-size: 0.8rem;
      color: #6b6a62;
    }}
    .save-note code {{
      background: #f0ede4;
      padding: 1px 5px;
      border-radius: 3px;
      font-size: 0.78rem;
    }}
  </style>
</head>
<body>
  <h1>{title_prefix}Eval Set Review</h1>
  <div class="explainer">
    Review all <strong id="total-count">0</strong> generated prompts below.
    Each has a toggle indicating whether it <strong>should trigger</strong> the skill.
    Flip any toggle to reclassify, then click <strong>Download eval-set.json</strong> and paste the file path into your terminal.
  </div>

  <div class="summary">
    <span class="summary-badge summary-trigger" id="count-trigger">0 trigger</span>
    <span class="summary-badge summary-no-trigger" id="count-no-trigger">0 no-trigger</span>
  </div>

  <ul class="prompt-list" id="prompt-list"></ul>

  <div class="actions">
    <button class="btn btn-primary" onclick="downloadJson()">Download eval-set.json</button>
    <span class="save-note">Then paste the downloaded path into your terminal (default: <code>~/Downloads/eval_set.json</code>)</span>
  </div>

  <script>
    const INITIAL = {eval_json_literal};

    // Mutable state: array of {{query, should_trigger}}
    const items = INITIAL.map(d => ({{ query: d.query, should_trigger: !!d.should_trigger }}));

    function updateCounts() {{
      const t = items.filter(i => i.should_trigger).length;
      document.getElementById('total-count').textContent = items.length;
      document.getElementById('count-trigger').textContent = t + ' trigger';
      document.getElementById('count-no-trigger').textContent = (items.length - t) + ' no-trigger';
    }}

    function renderAll() {{
      const list = document.getElementById('prompt-list');
      list.innerHTML = '';

      items.forEach((item, idx) => {{
        const li = document.createElement('li');
        li.className = 'prompt-item ' + (item.should_trigger ? 'is-trigger' : 'is-no-trigger');

        const indexSpan = document.createElement('span');
        indexSpan.className = 'prompt-index';
        indexSpan.textContent = (idx + 1);

        const text = document.createElement('span');
        text.className = 'prompt-text';
        text.textContent = item.query;

        const wrap = document.createElement('div');
        wrap.className = 'toggle-wrap';

        const labelSpan = document.createElement('span');
        labelSpan.className = 'toggle-label ' + (item.should_trigger ? 'on' : 'off');
        labelSpan.textContent = item.should_trigger ? 'triggers' : 'no-trigger';

        const sw = document.createElement('label');
        sw.className = 'switch';
        sw.title = item.should_trigger ? 'Click to mark as should NOT trigger' : 'Click to mark as should trigger';

        const inp = document.createElement('input');
        inp.type = 'checkbox';
        inp.checked = item.should_trigger;
        inp.addEventListener('change', () => {{
          items[idx].should_trigger = inp.checked;
          renderAll();
        }});

        const slider = document.createElement('span');
        slider.className = 'slider';

        sw.appendChild(inp);
        sw.appendChild(slider);
        wrap.appendChild(labelSpan);
        wrap.appendChild(sw);

        li.appendChild(indexSpan);
        li.appendChild(text);
        li.appendChild(wrap);
        list.appendChild(li);
      }});

      updateCounts();
    }}

    function downloadJson() {{
      const blob = new Blob([JSON.stringify(items, null, 2)], {{type: 'application/json'}});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'eval_set.json';
      a.click();
    }}

    renderAll();
  </script>
</body>
</html>
"""
