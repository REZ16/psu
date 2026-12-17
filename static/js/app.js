// External file so the CSP can forbid inline scripts.
document.querySelectorAll("[data-counter]").forEach(function (el) {
  var max = el.getAttribute("maxlength");
  if (!max) return;
  var out = document.createElement("div");
  out.className = "form-text text-end counter";
  out.setAttribute("aria-live", "polite");
  el.insertAdjacentElement("afterend", out);
  var update = function () { out.textContent = el.value.length + " / " + max; };
  el.addEventListener("input", update);
  update();
});
document.querySelectorAll("[data-print]").forEach(function (b) {
  b.addEventListener("click", function () { window.print(); });
});

// Show / hide password toggle
document.querySelectorAll('input[type="password"]').forEach(function (el) {
  var wrap = document.createElement("div");
  wrap.className = "input-group";
  el.parentNode.insertBefore(wrap, el);
  wrap.appendChild(el);
  var btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn btn-outline-secondary";
  btn.textContent = "Show";
  btn.setAttribute("aria-label", "Show password");
  btn.setAttribute("aria-pressed", "false");
  btn.addEventListener("click", function () {
    var show = el.type === "password";
    el.type = show ? "text" : "password";
    btn.textContent = show ? "Hide" : "Show";
    btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
    btn.setAttribute("aria-pressed", String(show));
  });
  wrap.appendChild(btn);
});

// Fixed domain suffix next to a field (e.g. "@eng.psu.edu.eg"); hidden if the user types a full address.
document.querySelectorAll("[data-suffix]").forEach(function (el) {
  var wrap = document.createElement("div");
  wrap.className = "input-group";
  el.parentNode.insertBefore(wrap, el);
  wrap.appendChild(el);
  var tag = document.createElement("span");
  tag.className = "input-group-text";
  tag.textContent = el.getAttribute("data-suffix");
  wrap.appendChild(tag);
  var sync = function () { tag.hidden = el.value.indexOf("@") !== -1; };
  el.addEventListener("input", sync);
  sync();
});
