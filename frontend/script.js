/* Script switch: show Hindi text (Devanagari) in Gujarati letters, or Gujarati text in Devanagari.
   The two scripts come from the same family and Unicode lays them out letter for letter, 0x180 apart, so the switch is
   exact for every letter both scripts have. It changes the letters only, not the words or spelling: "रानी" becomes
   "રાની", not the usual Gujarati spelling "રાણી". Letters with no partner are left as they are, and the danda "।" is
   shared by both scripts. window.VirasatScript.button(element) adds a switch for the text inside element. */
(function () {
  var OFFSET = 0x180;
  // Gujarati letters and signs that exist in Unicode (U+0A80 to U+0AFF has gaps)
  var GU_RANGES = [[0x0A81, 0x0A83], [0x0A85, 0x0A8D], [0x0A8F, 0x0A91], [0x0A93, 0x0AA8], [0x0AAA, 0x0AB0], [0x0AB2, 0x0AB3],
    [0x0AB5, 0x0AB9], [0x0ABC, 0x0AC5], [0x0AC7, 0x0AC9], [0x0ACB, 0x0ACD], [0x0AD0, 0x0AD0], [0x0AE0, 0x0AE3], [0x0AE6, 0x0AF1]];
  // Devanagari letters with a dot below (क़, ज़, फ़ …) are single code points; Gujarati writes them as letter + nukta
  var NUKTA_FORMS = { 0x0958: 0x0915, 0x0959: 0x0916, 0x095A: 0x0917, 0x095B: 0x091C, 0x095C: 0x0921, 0x095D: 0x0922, 0x095E: 0x092B, 0x095F: 0x092F };

  function isGujarati(cp) {
    for (var i = 0; i < GU_RANGES.length; i++) if (cp >= GU_RANGES[i][0] && cp <= GU_RANGES[i][1]) return true;
    return false;
  }
  function toGujarati(text) {
    var out = '';
    for (var i = 0; i < text.length; i++) {
      var cp = text.charCodeAt(i);
      if (NUKTA_FORMS[cp]) { out += String.fromCharCode(NUKTA_FORMS[cp] + OFFSET, 0x0ABC); continue; }
      if (cp >= 0x0900 && cp <= 0x097F && cp !== 0x0964 && cp !== 0x0965 && isGujarati(cp + OFFSET)) { out += String.fromCharCode(cp + OFFSET); continue; }
      out += text[i];
    }
    return out;
  }
  function toDevanagari(text) {
    var out = '';
    for (var i = 0; i < text.length; i++) {
      var cp = text.charCodeAt(i);
      out += cp >= 0x0A80 && cp <= 0x0AFF && isGujarati(cp) ? String.fromCharCode(cp - OFFSET) : text[i];
    }
    return out;
  }
  /** Which of the two scripts the text is mostly in: 'hi' (Devanagari), 'gu' (Gujarati) or null. */
  function scriptOf(text) {
    var deva = (String(text).match(/[ऀ-ॿ]/g) || []).length, guj = (String(text).match(/[઀-૿]/g) || []).length;
    if (!deva && !guj) return null;
    return deva >= guj ? 'hi' : 'gu';
  }
  function convert(text, to) { return to === 'gu' ? toGujarati(text) : toDevanagari(text); }

  /* Switch every piece of text inside an element, keeping any highlights or links around it. */
  function button(element, label) {
    if (!element) return null;
    var from = scriptOf(element.textContent);
    if (!from) return null;
    var other = from === 'hi' ? 'gu' : 'hi';
    var names = { hi: 'Devanagari', gu: 'Gujarati' };
    var original = new Map(), switched = false;
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'link script-switch';
    b.setAttribute('aria-pressed', 'false');
    b.textContent = 'Show in ' + names[other] + ' script';
    b.title = 'Same words in the other script. Letters change, spelling does not.';
    b.addEventListener('click', function () {
      switched = !switched;
      var walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
      for (var node = walker.nextNode(); node; node = walker.nextNode()) {
        if (switched) { original.set(node, node.nodeValue); node.nodeValue = convert(node.nodeValue, other); }
        else if (original.has(node)) node.nodeValue = original.get(node);
      }
      b.textContent = switched ? 'Show in ' + names[from] + ' script' : 'Show in ' + names[other] + ' script';
      b.setAttribute('aria-pressed', String(switched));
      if (label) label(switched ? other : from);
    });
    return b;
  }

  window.VirasatScript = { toGujarati: toGujarati, toDevanagari: toDevanagari, scriptOf: scriptOf, convert: convert, button: button };
})();
