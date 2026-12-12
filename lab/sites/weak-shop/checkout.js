document.addEventListener("DOMContentLoaded", function () {
  var chosen = "";
  var trigger = document.getElementById("picker-trigger");
  var options = document.querySelectorAll(".picker-option");
  options.forEach(function (opt) {
    opt.addEventListener("click", function () {
      options.forEach(function (o) { o.classList.remove("selected"); });
      opt.classList.add("selected");
      chosen = opt.getAttribute("data-value") || opt.textContent.trim();
      if (trigger) { trigger.textContent = chosen; }
    });
  });
  var btn = document.getElementById("continue-btn");
  var stage = document.getElementById("order-stage");
  if (!btn || !stage) return;
  btn.addEventListener("click", function (ev) {
    ev.preventDefault();
    var nameVal = (document.getElementById("c-name") || {}).value || "Test Customer";
    var qty = chosen || "Not selected";
    stage.innerHTML =
        "<h1>Review your order</h1>" +
        "<p>Please check your order below. Nothing is charged on this page.</p>" +
        "<table>" +
        "<tr><th>Store</th><td>Lab Loom House</td></tr>" +
        "<tr><th>Product</th><td>Lab Handwoven Cotton Rug</td></tr>" +
        "<tr><th>Customer</th><td>" + nameVal + "</td></tr>" +
        "<tr><th>Option</th><td>" + qty + "</td></tr>" +
                "</table>" +
        "<div style=\"margin-top:1.25rem;\"><button type=\"button\" class=\"btn\" id=\"place-order-btn\">Place order</button></div>";
    var fb = document.getElementById("place-order-btn");
    if (fb) { fb.addEventListener("click", function (e) { e.preventDefault(); }); }
  });
});
