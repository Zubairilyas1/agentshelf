document.addEventListener("DOMContentLoaded", function () {
  var el = document.getElementById("dynamic-price");
  if (!el) return;
  el.innerHTML = "<p style=\"font-size:1.4rem;font-weight:700;\">PKR 8,900</p><p>In stock</p>";
});
