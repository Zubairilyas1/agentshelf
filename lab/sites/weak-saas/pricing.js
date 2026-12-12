document.addEventListener("DOMContentLoaded", function () {
  var el = document.getElementById("dynamic-pricing");
  if (!el) return;
  el.innerHTML = "<p><strong>PKR 2,000</strong> per user per month</p>" +
    "<p>Team plan: <strong>PKR 15,000</strong> per month for up to 10 users</p>";
});
