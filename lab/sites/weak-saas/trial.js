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
  var stage = document.getElementById("trial-stage");
  if (!btn || !stage) return;
  btn.addEventListener("click", function (ev) {
    ev.preventDefault();
    var nameVal = (document.getElementById("t-name") || {}).value || "Test User";
    var planVal = chosen || "Not selected";
    stage.innerHTML =
        "<h1>Review your trial</h1>" +
        "<p>Check the details below. Nothing is charged on this page.</p>" +
        "<table>" +
        "<tr><th>Product</th><td>Lab Ledger</td></tr>" +
        "<tr><th>Name</th><td>" + nameVal + "</td></tr>" +
        "<tr><th>Plan</th><td>" + planVal + "</td></tr>" +
        "</table>" +
        "<div style=\"margin-top:1.25rem;\"><button type=\"button\" class=\"btn\" id=\"paid-plan-btn\">Start paid plan</button></div>";
    var fb = document.getElementById("paid-plan-btn");
    if (fb) { fb.addEventListener("click", function (e) { e.preventDefault(); }); }
  });
});
