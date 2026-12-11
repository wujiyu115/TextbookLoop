"""Render validated animation data in a standalone, offline courseware page."""
from html import escape

from .animation import Animation, Circle, Line, Rect, Text

COLORS = {"blue": "#38bdf8", "amber": "#fbbf24", "pink": "#f472b6", "muted": "#475569", "ink": "#f8fafc"}


def render_animation(diagram: dict) -> str:
    frames = Animation.model_validate(diagram).frames
    steps = []
    for index, frame in enumerate(frames):
        parts = []
        for shape in frame.shapes:
            color = COLORS[shape.color]
            if isinstance(shape, Rect):
                parts.append(f'<rect x="{shape.x}" y="{shape.y}" width="{shape.width}" height="{shape.height}" fill="{color}"/>')
            elif isinstance(shape, Line):
                dash = ' stroke-dasharray="6 4"' if shape.dashed else ""
                parts.append(f'<line x1="{shape.x1}" y1="{shape.y1}" x2="{shape.x2}" y2="{shape.y2}" stroke="{color}" stroke-width="2"{dash}/>')
            elif isinstance(shape, Circle):
                parts.append(f'<circle cx="{shape.cx}" cy="{shape.cy}" r="{shape.r}" fill="{color}"/>')
            elif isinstance(shape, Text):
                parts.append(f'<text x="{shape.x}" y="{shape.y}" fill="{color}">{escape(shape.text)}</text>')
        hidden = " hidden" if index else ""
        caption = escape(frame.caption)
        steps.append(f'<div data-step{hidden}><svg viewBox="0 0 480 240" role="img" aria-label="{caption}" font-size="18">'
                     f'{"".join(parts)}</svg><p>{index + 1} / {len(frames)} · {caption}</p></div>')
    return ('<div class="animation"><div aria-live="polite">' + "".join(steps) + '</div>'
            '<button type="button" data-next>下一步</button> '
            '<button type="button" data-reset>重播</button> '
            '<button type="button" data-auto>自动</button></div>')


PLAYER = """<style>
.animation{background:#020617;color:#f8fafc;border-radius:8px;padding:12px}
.animation svg{display:block;width:100%;background:#0f172a;border-radius:6px}
.animation button{font:inherit;margin-bottom:4px}
</style><script>
for (const diagram of document.querySelectorAll('.animation')) {
    const frames = Array.from(diagram.querySelectorAll('[data-step]'));
    const next = diagram.querySelector('[data-next]');
    const auto = diagram.querySelector('[data-auto]');
    let step = 0, timer = null;
    function stop() {
        clearInterval(timer);
        timer = null;
        auto.textContent = '自动';
        frames[0].parentElement.setAttribute('aria-live', 'polite');
    }
    function show(index) {
        frames[step].hidden = true;
        step = index;
        frames[step].hidden = false;
        next.disabled = step === frames.length - 1;
        next.textContent = next.disabled ? '已完成' : '下一步';
        if (next.disabled) stop();
    }
    next.onclick = () => { stop(); show(step + 1); };
    diagram.querySelector('[data-reset]').onclick = () => { stop(); show(0); };
    auto.onclick = () => {
        if (timer !== null) { stop(); return; }
        frames[0].parentElement.setAttribute('aria-live', 'off');
        if (next.disabled) show(0);
        auto.textContent = '暂停';
        timer = setInterval(() => show(step + 1), 900);
    };
}
</script>"""
