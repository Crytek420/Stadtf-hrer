/* Hell oder dunkel. Steht im Kopf der Seite, damit sie beim Start nicht weiß aufblitzt. */
'use strict';
const Design = (() => {
  const medium = matchMedia('(prefers-color-scheme: dark)'), SF = window.SF;
  // In der App sagt Android Bescheid: Die WebView meldet dort immer „hell“, weil das App-Thema hell ist.
  let nacht = SF && SF.nacht ? SF.nacht() : medium.matches, wahl = 'auto';
  try { wahl = JSON.parse(localStorage.getItem('einst') || '{}').design || 'auto'; } catch (e) { }
  function zeig() { const d = wahl === 'dunkel' || wahl === 'auto' && nacht; document.documentElement.dataset.design = d ? 'dunkel' : 'hell'; if (SF && SF.grund) SF.grund(d); }
  window.sfNacht = n => { nacht = n; zeig(); };
  if (!(SF && SF.nacht)) medium.addEventListener('change', e => window.sfNacht(e.matches));
  zeig();
  return { setz(w) { wahl = w; zeig(); } };
})();
