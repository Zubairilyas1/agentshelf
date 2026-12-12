document.addEventListener("DOMContentLoaded", function () {
  var container = document.getElementById("dynamic-fees");
  if (!container) return;
  container.innerHTML =
    "<h2>Consultation &amp; Treatment Fee Schedule</h2>" +
    "<p>Standard Consultation Fee: <strong>PKR 2,500</strong></p>" +
    "<ul>" +
    "<li>General dental checkup &amp; consultation: PKR 2,500</li>" +
    "<li>Scaling and polishing: PKR 4,500</li>" +
    "<li>Composite filling: PKR 3,500</li>" +
    "<li>Kids dentistry consultation: PKR 2,500</li>" +
    "<li>Teeth whitening session: PKR 14,000</li>" +
    "</ul>";
});
