"""Design tokens from the Figma prototype: same palette, same typeface."""

BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap');
:root{--bg:#e9eefb;--ink:#14213d;--mute:#51607f;--card:#fff;--line:#d3dcf0;--blue:#2347b8;--green:#167a4f;
--red:#b3261e;--amber:#9a4a06;--amberbg:#fdecd2;--page:#f5f7fd;--tint:#dfe7fa;--ok:#d8f0e3}
html,body,[class*="st-"],.stApp{font-family:"Atkinson Hyperlegible",system-ui,sans-serif}
header[data-testid="stHeader"],footer,#MainMenu{display:none!important}
.block-container{max-width:460px;padding:1rem 1rem 2rem}
.chip{background:var(--card);border:1px solid var(--line);border-radius:99px;padding:3px 10px;font-size:.85rem;display:inline-block;margin:0 6px 6px 0}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:8px;font-weight:700;margin-bottom:8px}
.brand{font-size:1.1rem;font-weight:700}
.greet{font-size:1.2rem;font-weight:700;margin:6px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:12px;margin:6px 0}
.hero{display:flex;flex-direction:column;gap:6px;align-items:flex-start;border-radius:20px;padding:16px;background:var(--tint);margin:8px 0}
.hero.cream{background:var(--amberbg);color:var(--amber)}
.hero.ok-bg{background:var(--ok)}
.big{font-size:1.6rem;font-weight:700;margin:4px 0;line-height:1.2}
.txt{font-size:1.15rem;margin:0}
.muted{color:var(--mute);font-size:.9rem;margin:0}
.muted.inherit{color:inherit}
.center{text-align:center}
.ico{font-size:2.6rem}
.row{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px 12px;border-radius:12px;background:var(--card);border:1px solid var(--line);font-size:.95rem;margin:6px 0}
.row.now{border:2px solid var(--blue)}
.ok{color:var(--green);font-weight:700}
.banner{background:var(--amberbg);color:var(--amber);border-radius:12px;padding:10px 12px;font-weight:700;margin:6px 0}
.banner.red{background:var(--red);color:#fff}
.call{background:var(--red);color:#fff;border-radius:12px;padding:10px 12px;font-weight:700;margin:6px 0}
.alert{border-left:6px solid var(--amber)}
.alert.u{border-left-color:var(--red)}
.alert.good{border-left-color:var(--green)}
.tag{font-size:.75rem;font-weight:700;padding:2px 8px;border-radius:99px;background:var(--amberbg);color:var(--amber)}
.tag.u{background:var(--red);color:#fff}
.err{color:var(--red);font-weight:700;font-size:.9rem;margin:2px 0}
.sec{font-size:1rem;font-weight:700;margin:14px 0 4px}
.line{display:flex;gap:8px;align-items:center;justify-content:space-between}
/* Big Done / Help buttons for Nora */
.st-key-btn_done button{background:var(--green);color:#fff;font-size:1.25rem;font-weight:700;padding:16px;border-radius:16px;border:2px solid transparent;width:100%}
.st-key-btn_done button:hover{background:var(--green);color:#fff;border-color:#fff}
.st-key-btn_help button{background:#fff;color:var(--red);font-size:1.25rem;font-weight:700;padding:16px;border-radius:16px;border:2px solid var(--red);width:100%}
.st-key-btn_help button:disabled{color:var(--mute);border-color:var(--line)}
@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
"""

RTL_CSS = ".block-container{direction:rtl;text-align:right}"
LTR_CSS = ".block-container{direction:ltr;text-align:left}"
