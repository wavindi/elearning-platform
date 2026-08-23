// Runtime DOM localization: translates text nodes, placeholders, titles and
// aria-labels using the window.I18N dictionary (English -> locale).
// Dynamically injected content (view re-renders) is covered by MutationObserver.
(function () {
  var D = window.I18N || {};
  var keys = Object.keys(D).sort(function (a, b) { return b.length - a.length });
  if (!keys.length) { window.trText = function (s) { return s }; return }
  function tr(s) {
    if (!s) return s;
    var out = s;
    for (var i = 0; i < keys.length; i++) out = out.split(keys[i]).join(D[keys[i]]);
    return out;
  }
  window.trText = tr;
  var SKIP = ['SCRIPT', 'STYLE', 'TEXTAREA'];
  function node(n) {
    if (n.nodeType === 3 && n.parentElement && SKIP.indexOf(n.parentElement.tagName) < 0 && !n.parentElement.isContentEditable) {
      var x = tr(n.nodeValue);
      if (x !== n.nodeValue) n.nodeValue = x;
    } else if (n.nodeType === 1) {
      ['placeholder', 'title', 'aria-label'].forEach(function (a) {
        if (n.hasAttribute(a)) n.setAttribute(a, tr(n.getAttribute(a)));
      });
      for (var c = 0; c < n.childNodes.length; c++) node(n.childNodes[c]);
    }
  }
  var pending = false;
  var obs = new MutationObserver(function (ms) {
    if (pending) return;
    pending = true;
    setTimeout(function () { pending = false; node(document.body) }, 30);
  });
  obs.observe(document.documentElement, { childList: true, subtree: true, characterData: false });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { node(document.body) });
  else node(document.body);
})();
