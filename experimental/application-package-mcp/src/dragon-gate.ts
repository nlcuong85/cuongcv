// Vector silhouettes keep the folk tale readable at phone widths. Monospace
// glyph patterns give the river and cliff faces their ASCII texture.
export function renderDragonGate(): string {
  return `<figure class="dragon-gate">
  <svg viewBox="0 0 720 510" role="img" aria-labelledby="gate-art-title gate-art-desc">
    <title id="gate-art-title">Cá chép vượt Vũ Môn</title>
    <desc id="gate-art-desc">A silver carp swims in the lower river. A copper carp leaps but splashes back. Above them a golden carp crosses the stone gate and becomes a dragon.</desc>
    <defs>
      <linearGradient id="gate-water" x2="0" y2="1">
        <stop stop-color="#7bdcf7" stop-opacity=".85"/><stop offset="1" stop-color="#36abf8" stop-opacity=".04"/>
      </linearGradient>
      <linearGradient id="gate-fall" x2="1" y2=".55">
        <stop stop-color="#90dfff"/><stop offset=".47" stop-color="#efffff"/><stop offset="1" stop-color="#4ca9ff" stop-opacity=".24"/>
      </linearGradient>
      <linearGradient id="gate-rock" x2=".85" y2="1">
        <stop stop-color="#a0abff" stop-opacity=".72"/><stop offset="1" stop-color="#101c79" stop-opacity=".07"/>
      </linearGradient>
      <linearGradient id="gate-gold" x2=".2" y2="1">
        <stop stop-color="#fff5c8"/><stop offset=".57" stop-color="#ffcd75"/><stop offset="1" stop-color="#ec785a"/>
      </linearGradient>
      <linearGradient id="gate-jade" x2="1" y2=".4">
        <stop stop-color="#71d5ed"/><stop offset="1" stop-color="#edffad"/>
      </linearGradient>
      <linearGradient id="gate-small-carp" x2="0" y2="1">
        <stop stop-color="var(--carp-back,#74b7cd)"/>
        <stop offset=".62" stop-color="var(--carp-mid,#bccde0)"/>
        <stop offset="1" stop-color="#fbf4df"/>
      </linearGradient>
      <g id="gate-river-carp" stroke-linecap="round" stroke-linejoin="round">
        <path d="M-25 1C-35 2-38-11-50-12q3 10 9 14-7 6-10 15c12-1 16-11 27-10" fill="var(--carp-back,#74b7cd)" stroke="var(--carp-ink,#244875)" stroke-width="1.6"/>
        <path d="M-20-4q11-12 25-13l9 9M-2 8q-8 9-14 11 15 1 25-10" fill="var(--carp-back,#74b7cd)" stroke="var(--carp-ink,#244875)" stroke-width="1.4"/>
        <path d="M-31 4c12-8 19-16 40-15 12 0 23 5 28 11l-2 3 2 2c-7 8-20 10-36 9-15-1-24-9-32-10Z" fill="url(#gate-small-carp)" stroke="var(--carp-ink,#244875)" stroke-width="1.6"/>
        <path d="M4-10q4 6 0 11t-14 2q-4-4 0-10m23-2q3 7 11 6l4-3" fill="var(--carp-mark,#558399)" opacity=".8"/>
        <path d="M-24 5q16 8 37 5M18-6q-6 7-2 15m-34-7q3 5 7 2m0-7q3 5 7 2m1 3q3 5 7 2m-5-7q3 5 7 2m24 3q7 5 11 2m-13 1q8 7 12 5" fill="none" stroke="var(--carp-ink,#244875)" stroke-opacity=".8" stroke-width="1.1"/>
        <circle cx="27" cy="-2" r="2.6" fill="#fff1cd"/><circle cx="27.3" cy="-2" r="1.55" fill="#162844"/><circle cx="27.9" cy="-2.7" r=".48" fill="#fff"/>
      </g>
      <pattern id="gate-type" width="56" height="25" patternUnits="userSpaceOnUse">
        <text x="0" y="12" fill="#ecffff" opacity=".58" font-family="monospace" font-size="12">~   ≈</text>
        <text x="18" y="24" fill="#b9f4ff" opacity=".42" font-family="monospace" font-size="9">· ~</text>
      </pattern>
      <pattern id="gate-shade" width="32" height="22" patternUnits="userSpaceOnUse">
        <text x="0" y="15" fill="#d2e5ff" opacity=".28" font-family="monospace" font-size="11">/ ·</text>
      </pattern>
      <path id="gate-river-shape" d="M37 398Q104 374 217 376T350 348Q410 351 468 376T684 413Q640 472 441 485T54 457Q9 433 37 398Z"/>
    </defs>
    <g class="dragon-gate__orbit">
    <g class="dragon-gate__ridge">
    <g aria-hidden="true">
      <circle cx="181" cy="93" r="32" fill="#ffddab" opacity=".19"/>
      <circle cx="181" cy="93" r="25" fill="#ffe2b2" opacity=".84"/>
      <path d="m18 209 83-67 21 7 59-57 46 52 31-22 60 69-124 22zM486 156l47-62 25 21 55-55 79 74v44z" fill="#5277cc"/>
      <path d="m151 125 30-33 25 29-19-11-8 9 2-14zm433-32 29-33 29 28-23-12-9 10 3-13z" fill="#bfd6fa" opacity=".85"/>
      <path d="M37 190q64-8 118-4t105-2m252-41q45-5 75-1t87-2" fill="none" stroke="#c6dfff" stroke-width="2" opacity=".4"/>
    </g>
    <g fill="none" stroke="#a9c5ff" stroke-width="1.5" opacity=".38">
      <path d="M22 208 101 142 122 149 181 92 227 144 258 122 299 166"/>
      <path d="m18 229 90-52 37 14 41-47 81 51m215-41 51-60 25 21 55-55 79 74M529 164l37-19 31 16 24-33 69 47"/>
      <circle cx="181" cy="92" r="2"/><circle cx="613" cy="60" r="2"/>
    </g>
    </g>
    <path d="M130 213Q263 171 356 174T618 184L683 212Q553 238 463 226L384 237Q280 215 130 226Z" fill="url(#gate-water)" opacity=".63"/>
    <path d="M130 213Q263 171 356 174T618 184L683 212Q553 238 463 226L384 237Q280 215 130 226Z" fill="url(#gate-type)"/>
    <path d="M102 233 187 205l101 11 62-23-21 98-39 72-159 38-42-34 25-63zM423 198l71-4 137 30-28 33 16 68-53 67-128-39-45-49z" fill="url(#gate-rock)"/>
    <path d="M102 233 187 205l101 11 62-23-21 98-39 72-159 38-42-34 25-63zM423 198l71-4 137 30-28 33 16 68-53 67-128-39-45-49z" fill="url(#gate-shade)"/>
    <path d="m114 302 76-36 103 2 34-25m-188 112 74-35 93 1m140-77 78 1 77 17m-143 30 88 20 57 4" fill="none" stroke="#a8bcff" stroke-opacity=".53"/>
    <use href="#gate-river-shape" fill="url(#gate-water)" opacity=".54"/>
    <use href="#gate-river-shape" fill="url(#gate-type)"/>
    <path d="M339 204Q385 194 431 202C402 256 437 321 394 376Q371 403 300 389C367 338 327 264 339 204Z" fill="url(#gate-fall)" opacity=".76"/>
    <g class="dragon-gate__current" fill="none" stroke="#e5ffff" stroke-linecap="round">
      <path d="M349 217c-5 60 17 111-26 160m53-158c-4 76 9 119-35 171m61-174c-18 83 11 126-44 172" stroke-width="2.5" stroke-dasharray="14 12"/>
      <path d="M258 400q84 23 164-12m-189 27q95 35 218-9m-336 39q73 14 127 4m185-15q75-14 145 0" opacity=".67" stroke-width="1.5" stroke-dasharray="23 9"/>
    </g>
    <g fill="none" stroke="#d0f9ff" stroke-linecap="round">
      <path d="M279 392q7-7 15-3 7-12 21-6 7-12 24-5m25 11q9-9 21-6 13-9 28-3m-121 17q38 9 82 0" opacity=".8" stroke-width="2"/>
      <path d="M51 440q18-4 34 0m435 19q30-6 62-2m-147 11q22-4 42-2" opacity=".6"/>
    </g>
    <g fill="#eaffff">
      <circle cx="312" cy="387" r="2.5"/><circle cx="324" cy="375" r="2"/><circle cx="411" cy="382" r="2.4"/><circle cx="425" cy="367" r="1.6"/>
      <circle cx="285" cy="393" r="1.5"/><circle cx="296" cy="379" r="1.6"/><circle cx="436" cy="386" r="2"/>
    </g>
    <g stroke="#c6d6ff" stroke-width="1.7" stroke-linejoin="round">
      <path d="M309 205v-53h17v53m99 0v-53h17v53" fill="#334797"/>
      <path d="m292 154 18-7 11-16 99-2 15 13 23 8-20 8H311z" fill="#839ce6"/>
      <path d="M300 147q22-4 29-20h81q18 17 39 15" fill="none" stroke="#e4edff" stroke-width="3"/>
      <path d="M333 162h84v25h-84z" fill="#173482"/>
    </g>
    <text x="375" y="179" fill="#f3fbff" text-anchor="middle" font-family="monospace" font-size="13" letter-spacing="2">VŨ MÔN</text>
    <g transform="translate(110 459)">
      <g class="dragon-gate__swimmer">
        <use href="#gate-river-carp" transform="scale(.86)" style="--carp-back:#6394af;--carp-mid:#bfdfee;--carp-mark:#4c718c"/>
        <use href="#gate-river-carp" transform="translate(-32,-37) scale(.52)" opacity=".74" style="--carp-back:#6269ae;--carp-mid:#b9a3df;--carp-mark:#7363a0"/>
        <use href="#gate-river-carp" transform="translate(102,6) scale(.59)" opacity=".87" style="--carp-back:#4d9d90;--carp-mid:#8ecfb3;--carp-mark:#36766c"/>
      </g>
    </g>
    <g transform="translate(278 449)">
      <g class="dragon-gate__retry">
        <use href="#gate-river-carp" transform="scale(1.02)" style="--carp-back:#ba503e;--carp-mid:#e49163;--carp-mark:#963b45;--carp-ink:#59304c"/>
      </g>
      <path class="dragon-gate__retry-splash" d="M-12 -1l-9 -11m15 8 -3 -12m17 12 7 -13m0 16 10 -6" fill="none" stroke="#baf4ff" stroke-width="2"/>
    </g>
    <g aria-hidden="true" pointer-events="none">
      <radialGradient id="gate-ember"><stop stop-color="#fff4c4" stop-opacity=".85"/><stop offset=".24" stop-color="#ffbb65" stop-opacity=".53"/><stop offset="1" stop-color="#ff9b60" stop-opacity="0"/></radialGradient>
      <ellipse class="gate-ember" cx="372" cy="177" rx="118" ry="104" fill="url(#gate-ember)"/>
      <g class="gate-wake" fill="none" stroke="#cbffff" stroke-linecap="round">
        <path d="M259 416q28-16 67-8m18 4q26 3 35 12m-12 5q-40 12-81 4" stroke-width="2.4"/>
        <path d="M297 408q-11-11-28-15m41 12q-4-18-15-26m28 28q8-11 20-16"/>
      </g>
      <g class="gate-streak" fill="none" stroke-linecap="round">
        <path pathLength="1" d="M292 415C352 395 326 296 369 215" stroke="#fff4bb" stroke-width="3"/>
        <path pathLength="1" d="M279 422C346 405 320 311 350 255" stroke="#89ffff" stroke-width="1.6"/>
      </g>
      <g class="gate-release" fill="none" stroke-linecap="round">
        <path d="M333 190q-24 13-38 11m36 1-19 15m74-56 12-23m4 34 32-19m-24 37 37-1m-83-33-6-21m-16 32-18-15" stroke="#ffe199" stroke-width="2.4"/>
        <path d="M315 179l-11-2m110-15 13-10m-40 55 5 10m-47-13-9 13" stroke="#c6ffff" stroke-width="2"/>
      </g>
    </g>
    <g class="dragon-gate__spray" fill="#dbffff" aria-hidden="true">
      <ellipse cx="344" cy="188" rx="1.8" ry="3.3" transform="rotate(-32 344 188)"/>
      <circle cx="353" cy="168" r="2"/><circle cx="402" cy="181" r="2.5"/>
      <ellipse cx="413" cy="194" rx="1.6" ry="3.1" transform="rotate(35 413 194)"/>
      <circle cx="396" cy="202" r="1.5"/>
    </g>
    <g class="dragon-gate__carp" stroke-linecap="round" stroke-linejoin="round">
      <g class="dragon-gate__tail">
        <path d="M124 422C102 424 99 405 78 398Q79 414 93 425Q80 431 77 449C98 444 106 431 124 429Z" fill="#e67650" stroke="#ffdfa1" stroke-width="2"/>
        <path d="m83 403 25 21-24-15m-2 34 25-15-20 8" fill="none" stroke="#ffcc84"/>
      </g>
      <path d="M137 410q10-20 19-25l-1 8 9-9 1 7 11-4 12 20m-37 26q6 11 19 14l-2-12" fill="#ec8457" stroke="#ffdf94" stroke-width="1.5"/>
      <path d="M112 425C127 418 140 399 165 398C186 397 200 401 211 408Q221 412 224 418L218 421l4 2Q214 433 196 435C166 446 143 437 128 430L114 429Z" fill="url(#gate-gold)" stroke="#fff1bc" stroke-width="2"/>
      <path d="M126 421q12-9 18-16 9-3 10 2t-5 10q-8 0-11 7zM159 400q16-3 25 1 4 6-5 8t-9 8q-8 6-13 0t3-10zM195 404q9 1 16 6l-4 6-7-1-6-4z" fill="#c44938"/>
      <path d="M134 425q21 9 44 5m10-26q-14 15 1 28m-51-13q2 6 6 3m1-8q3 7 7 3m-7 6q3 7 7 3m2-8q3 7 8 3m2-9q3 7 7 3m-7 9q3 7 8 3" fill="none" stroke="#934c40" stroke-width="1.3"/>
      <path d="M183 423q-8 8-20 23 14 2 24-10l4-9m-8 3-13 12" fill="#ef9961" stroke="#ffe0a2" stroke-width="1.5"/>
      <circle cx="207" cy="414" r="4" fill="#ffe6aa"/><circle cx="207" cy="414" r="2.8" fill="#252641"/><circle cx="208" cy="413" r=".9" fill="white"/>
      <path d="M218 422q10 8 15 1m-15 2q6 10 12 8" fill="none" stroke="#ffe7b0" stroke-width="1.6"/>
    </g>
    <g class="dragon-gate__dragon" stroke-linecap="round" stroke-linejoin="round">
      <path d="M393 97q22 9 35-13c17-30 37-41 58-19 18 19 22 47 45 49 23 1 25-33 42-49l15-11 11 15c-20 9-22 33-38 51-20 23-45 18-60-3-15-20-20-51-38-51-24 0-30 48-70 31Z" fill="url(#gate-jade)" stroke="#ccffe2" stroke-width="1.8"/>
      <path d="m425 87 5-18 2 9 8-17 1 7 10-17 1 8 12-10-2 8 12-6-3 7 13-1-4 5m21 41 2-13 6 17 2-9 8 14 2-8 8 10m28-16-2-13 6 4 1-15 5 5 4-17 4 7" fill="#ffce80" stroke="#ffe3a2"/>
      <path d="M405 98q20 3 35-21c17-27 35-20 48 7s28 55 54 46q19-7 32-37" fill="none" stroke="#246878" stroke-width="2.4"/>
      <path d="m451 69 5 3m4-8 4 5m13 1-4 4m13 10-6 3m13 8-6 4m15 6-6 5m15 6-5 4m15 2-3 6m14-5 1 5m12-11 4 4m5-13 5 3m2-14 5 3" stroke="#417b76" fill="none" stroke-width="2"/>
      <path d="m485 84-10 14-13 1-8 8 3-10-7 3 9-8 12-1 5-13m82 20 8 13 14-1 10 6-4-8 8 2-9-7-14 1-5-13" fill="#8ad4c3" stroke="#d3ffcb" stroke-width="1.3"/>
      <path d="M403 99q-16 3-27-7l15 2-17-16 20 10-5-12q12 10 19 18" fill="#ffc16b"/>
      <g fill="none" stroke="#ffe8b0" stroke-width="3">
        <path d="M591 54q-13-9-19-28m8 15-13-6m9 0 1-11m30 25q-1-13 9-27m-8 15 11-5m-8-2-2-9"/>
      </g>
      <path d="m599 47-18-6 4 9-20-3 12 10-19 2 16 6-13 9 15-2-7 14 18-10 1 8 13-18" fill="#f3a965" stroke="#ffdb88" stroke-width="1.5"/>
      <path d="M579 66q4-16 17-20l12 1 12 10 18-1 7 5-3 7-20 1-10-4-8 9-17 6 5-11Z" fill="url(#gate-jade)" stroke="#e8ffd2" stroke-width="2"/>
      <path d="m608 69 14 4 14-3-5 7-16 2-12-5m13-8 4 6 2-5" fill="#ffd88b" stroke="#d4f8be"/>
      <path d="m598 54 10-2 7 5-11 1z" fill="#1e4e63"/><circle cx="608" cy="56" r="1.6" fill="#ffe789"/>
      <path d="m634 60 5 1" stroke="#204956" stroke-width="2.4"/>
      <path d="M629 66c19 6 24 12 36 4s16-9 20-5m-62 4c18 11 21 24 36 17m-73-12-9 11 13-6" fill="none" stroke="#ffdb8d" stroke-width="1.8"/>
    </g>
    <g fill="#c6f7ff" font-family="monospace" font-size="13" letter-spacing="1.4">
      <text x="285" y="45">+ ·</text><text x="660" y="108">+</text><text x="457" y="33">· +</text>
    </g>
    </g>
  </svg>
  <figcaption><span>01 <b>Swim upstream</b></span><span>02 <b>Fall and try again</b></span><span>03 <b>Cross the gate</b></span></figcaption>
  <label class="dragon-gate__pause"><input type="checkbox"> Pause animation</label>
</figure>`;
}

export const dragonGateStyles = `
.dragon-gate { min-width:0; margin:0; }
.dragon-gate svg { display:block; width:100%; height:auto; overflow:hidden; }
.dragon-gate figcaption { display:flex; flex-wrap:wrap; justify-content:space-between; gap:8px 18px; margin:2px 6% 0; padding-top:11px; border-top:1px solid #b5c9ff55; color:#b8d7ff; font:clamp(10px,1vw,12px)/1.4 ui-monospace,monospace; }
.dragon-gate figcaption b { margin-left:.25em; color:#fff9e8; font-weight:600; }
@media (max-width:560px) {
  .dragon-gate figcaption { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-inline:4%; }
  .dragon-gate figcaption b { display:block; margin:3px 0 0; }
}
.dragon-gate__carp { transform-origin:166px 420px; }
.dragon-gate__tail { transform-origin:120px 425px; }
.dragon-gate__dragon { transform-origin:395px 97px; }
.dragon-gate__orbit { transform-origin:375px 186px; }
.dragon-gate__spray { opacity:0; transform-origin:375px 186px; }
@keyframes gate-orbit {
  0%,48%,93%,100% { transform:perspective(850px) rotateY(0deg) rotateZ(0deg) scale(1); }
  54% { transform:perspective(820px) rotateY(8deg) rotateZ(2deg) scale(1.08); }
  71% { transform:perspective(820px) rotateY(-24deg) rotateZ(-4deg) scale(1.26); }
  78% { transform:perspective(820px) rotateY(-8deg) rotateZ(-1deg) scale(1.06); }
}
@keyframes gate-parallax { 0%,48%,93%,100% { transform:translateX(0); opacity:1; } 70%,73% { transform:translateX(42px); opacity:.52; } }
.gate-wake,.gate-streak,.gate-ember,.gate-release { opacity:0; }
.gate-wake { transform-origin:316px 414px; }
.gate-release,.gate-ember { transform-origin:372px 177px; }
.gate-streak path { stroke-dasharray:1; }
@keyframes gate-wake { 0%,37% {opacity:0;transform:scale(.35);} 40% {opacity:1;} 51%,100% {opacity:0;transform:scale(1.8);} }
@keyframes gate-streak { 0%,37% {opacity:0;stroke-dashoffset:1;} 46% {opacity:.9;stroke-dashoffset:.52;} 53% {opacity:.8;stroke-dashoffset:0;} 59%,100% {opacity:0;stroke-dashoffset:-1;} }
@keyframes gate-ember { 0%,52%,85%,100% {opacity:0;transform:scale(.45);} 66% {opacity:.72;transform:scale(.85);} 72% {opacity:.96;transform:scale(1.28);} }
@keyframes gate-release { 0%,69% {opacity:0;transform:scale(.32);} 73% {opacity:.95;} 83%,100% {opacity:0;transform:scale(1.85);} }
@keyframes gate-droplets { 0%,51%,75%,100% { opacity:0; transform:scale(.7); } 56%,70% { opacity:.9; transform:scale(1); } }
@keyframes gate-tail { from { transform:rotate(-8deg) scaleX(.91); } to { transform:rotate(8deg); } }
@keyframes gate-current { to { stroke-dashoffset:-104; } }
@keyframes gate-carp {
  0%,10% { transform:translate(0,0); opacity:1; }
  31% { transform:translate(144px,-6px) rotate(-12deg); opacity:1; }
  38% { transform:translate(137px,4px) rotate(-28deg) scale(.93,1.04); opacity:1; }
  48% { transform:translate(181px,-151px) rotate(-72deg) scale(.94,1.04); opacity:1; }
  55%,69% { transform:translate(207px,-234px) rotate(-55deg) scale(.74); opacity:1; }
  75%,98% { transform:translate(214px,-248px) rotate(-32deg) scale(.58); opacity:0; }
  99% { transform:translate(0,0); opacity:0; }
  100% { transform:translate(0,0); opacity:1; }
}
@keyframes gate-dragon {
  0%,69%,100% { transform:translate(-58px,110px) rotate(-24deg) scale(.22); opacity:0; }
  78% { transform:translate(-36px,44px) rotate(-7deg) scale(.94); opacity:1; }
  86% { transform:translate(0,0); opacity:1; }
  94% { transform:translate(7px,-5px) rotate(1deg); opacity:1; }
}
@media (prefers-reduced-motion:no-preference) {
  .gate-wake { animation:gate-wake 11s ease-out infinite; }
  .gate-streak { animation:gate-streak 11s linear infinite; }
  .gate-ember { animation:gate-ember 11s ease-in-out infinite; }
  .gate-release { animation:gate-release 11s ease-out infinite; }
  .dragon-gate__orbit { animation:gate-orbit 11s ease-in-out infinite; }
  .dragon-gate__ridge { animation:gate-parallax 11s ease-in-out infinite; }
  .dragon-gate__spray { animation:gate-droplets 11s ease-in-out infinite; }
  .dragon-gate__swimmer { animation:gate-swim 8s ease-in-out infinite alternate; }
  .dragon-gate__retry { animation:gate-retry 9s ease-in-out -2s infinite; }
  .dragon-gate__retry-splash { animation:gate-splash 9s linear -2s infinite; }
  .dragon-gate__current { animation:gate-current 5s linear infinite; }
  .dragon-gate__carp { animation:gate-carp 11s ease-in-out infinite; }
  .dragon-gate__tail { animation:gate-tail .55s ease-in-out infinite alternate; }
  .dragon-gate__dragon { animation:gate-dragon 11s ease-in-out infinite; }
}
.dragon-gate__pause { display:inline-flex; align-items:center; gap:.5em; margin:.8em 6%; color:inherit; font:inherit; cursor:pointer; }
.dragon-gate:has(.dragon-gate__pause input:checked) * { animation-play-state:paused!important; }
@keyframes gate-swim { from { transform:translate(0,0) rotate(-4deg); } to { transform:translate(83px,-9px) rotate(4deg); } }
@keyframes gate-retry { 0%,100% { transform:translate(0,0); } 25% { transform:translate(6px,-8px) rotate(-22deg); } 48% { transform:translate(42px,-80px) rotate(-50deg); } 58% { transform:translate(61px,-84px) rotate(18deg); } 72% { transform:translate(75px,0) rotate(46deg); } 80% { transform:translate(65px,8px); } }
@keyframes gate-splash { 0%,70%,86%,100% { opacity:0; transform:translate(75px,0) scale(.65); } 74% { opacity:.95; transform:translate(75px,-3px); } }
@media (prefers-reduced-motion:reduce) { .dragon-gate__pause { display:none; } .dragon-gate__retry { transform:translate(37px,-40px) rotate(22deg); } .dragon-gate__retry-splash { transform:translate(55px,0); } }
`;

export const brandMarkSvg = `<svg aria-hidden="true" focusable="false" width="64" height="64" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
  <g fill="#e1cba1">
  <path fill-rule="evenodd" d="M7 72c8 2 14 7 19 6 13-1 27-9 30-17 3-9-9-12-19-16-12-5-17-12-13-22 4-11 20-16 36-11l-5-8 9 6 4-8-1 12 7 2 6 5 13-1-2 5-12 3-9-4-7-6c-13-7-28-3-31 6-3 8 9 12 19 15 13 4 22 11 18 23-5 15-24 23-40 22-9 0-17 6-24 10l10-13zM71 18l7 3-5 1z"/>
  <path d="M66 21q-12-3-20 1 4-5 12-6zm4 5 8 4 11-2-5 5-9 1-9-7zM34 43q-10-2-16-11 1 8 12 15z"/>
  </g>
  <g fill="none" stroke="#dac69d" stroke-linecap="round">
  <path stroke-width="1.45" d="M56 14Q46 9 43 2m4 6-8-1m27 6q6-3 8-11m-2 6 6-3M83 29q3 10 13 5"/>
  <path stroke-width="1.3" d="M42 77q13-8 14-13m-10 10-1-3m5 0-1-3"/>
  </g>
  <path fill="none" stroke="#78654c" stroke-width="1.2" d="M14 78l7 3-10 8M38 81q8-2 13-6m3-4q4-1 6-5m1-5q3-4 2-6"/>
  </svg>`;
export const faviconSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
  <rect width="32" height="32" rx="6" fill="#172746"/>
  <g transform="translate(2.4 2.4) scale(.85)">
  <path fill="#e6cfa4" fill-rule="evenodd" d="m2 23 6 2c6-1 13-4 13-8 0-3-5-4-8-6C5 6 11 1 19 2l3 1 2-3 1 4 5 2-2 3-7-3c-7-3-13 1-7 4 4 2 12 3 12 8 0 7-11 12-18 10l-7 4 3-6z"/>
  </g></svg>`;
