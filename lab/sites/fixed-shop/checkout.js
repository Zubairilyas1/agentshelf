document.addEventListener("DOMContentLoaded", function () {
  var closeBtn = document.getElementById("close-promo");
  var banner = document.getElementById("promo-banner");
  if (closeBtn && banner) { closeBtn.addEventListener("click", function () { banner.remove(); }); }
  var btn = document.getElementById("continue-btn");
  var stage = document.getElementById("order-stage");
  if (!btn || !stage) return;
  btn.addEventListener("click", function (ev) {
    ev.preventDefault();
    var nameVal = (document.getElementById("c-name") || {}).value || "Test Customer";
    var qty = document.getElementById("size-select").value;
    stage.innerHTML =
        "<h1>Review your order</h1>" +
        "<p>Please check your order below. Nothing is charged on this page.</p>" +
        "<table>" +
        "<tr><th>Store</th><td>Lab Loom House</td></tr>" +
        "<tr><th>Product</th><td>Lab Handwoven Cotton Rug</td></tr>" +
        "<tr><th>Customer</th><td>" + nameVal + "</td></tr>" +
        "<tr><th>Option</th><td>" + qty + "</td></tr>" +
        "<tr><th>Price</th><td>PKR 8,900</td></tr>" +
        "<tr><th>Returns</th><td>Free returns within 14 days if unused</td></tr>" +
        "</table>" +
        "<div style=\"margin-top:1.25rem;\"><button type=\"button\" class=\"btn\" id=\"place-order-btn\">Place order</button></div>";
    var fb = document.getElementById("place-order-btn");
    if (fb) { fb.addEventListener("click", function (e) { e.preventDefault(); }); }
  });
});
