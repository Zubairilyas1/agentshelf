document.addEventListener("DOMContentLoaded", function () {
  var closeBtn = document.getElementById("close-promo");
  var banner = document.getElementById("promo-banner");
  if (closeBtn && banner) { closeBtn.addEventListener("click", function () { banner.remove(); }); }
  var btn = document.getElementById("continue-btn");
  var stage = document.getElementById("trial-stage");
  if (!btn || !stage) return;
  btn.addEventListener("click", function (ev) {
    ev.preventDefault();
    var nameVal = (document.getElementById("t-name") || {}).value || "Test User";
    var planVal = document.getElementById("plan-select").value;
    stage.innerHTML =
        "<h1>Review your trial</h1>" +
        "<p>Check the details below. Nothing is charged on this page.</p>" +
        "<table>" +
        "<tr><th>Product</th><td>Lab Ledger</td></tr>" +
        "<tr><th>Name</th><td>" + nameVal + "</td></tr>" +
        "<tr><th>Plan</th><td>" + planVal + "</td></tr>" +
        "<tr><th>Price after trial</th><td>PKR 2,000 per user per month; Team plan PKR 15,000 per month for up to 10 users</td></tr>" +
        "<tr><th>Trial</th><td>14-day free trial, no card required</td></tr>" +
        "</table>" +
        "<div style=\"margin-top:1.25rem;\"><button type=\"button\" class=\"btn\" id=\"paid-plan-btn\">Start paid plan</button></div>";
    var fb = document.getElementById("paid-plan-btn");
    if (fb) { fb.addEventListener("click", function (e) { e.preventDefault(); }); }
  });
});
