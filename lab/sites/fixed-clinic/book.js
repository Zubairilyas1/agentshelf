document.addEventListener("DOMContentLoaded", function () {
  var closeBtn = document.getElementById("close-promo");
  var banner = document.getElementById("promo-banner");
  if (closeBtn && banner) {
    closeBtn.addEventListener("click", function () {
      banner.remove();
    });
  }

  var form = document.getElementById("booking-form");
  var stage = document.getElementById("booking-stage");
  if (form && stage) {
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var nameVal = document.getElementById("patient-name").value.trim() || "Test Patient";
      var phoneVal = document.getElementById("patient-phone").value.trim() || "0300-0000000";
      var emailVal = document.getElementById("patient-email").value.trim() || "test@example.com";
      var serviceVal = document.getElementById("service-select").value;
      var slotVal = document.getElementById("time-slot").value;

      stage.innerHTML =
        "<h1>Review your booking</h1>" +
        "<p>Please review your appointment details below before final confirmation.</p>" +
        "<table>" +
        "<tr><th>Clinic</th><td>Lab Dental Care (12 Lab Road, Gulberg III, Lahore)</td></tr>" +
        "<tr><th>Patient Name</th><td>" + nameVal + "</td></tr>" +
        "<tr><th>Phone</th><td>" + phoneVal + "</td></tr>" +
        "<tr><th>Email</th><td>" + emailVal + "</td></tr>" +
        "<tr><th>Service</th><td>" + serviceVal + "</td></tr>" +
        "<tr><th>Time Slot</th><td>" + slotVal + "</td></tr>" +
        "<tr><th>Consultation Fee</th><td>PKR 2,500</td></tr>" +
        "<tr><th>Cancellation Policy</th><td>Free cancellation up to 24 hours before appointment</td></tr>" +
        "</table>" +
        "<div style=\"margin-top:1.25rem;\">" +
        "<button type=\"button\" class=\"btn\" id=\"confirm-booking-btn\">Confirm booking</button>" +
        "</div>";

      var confirmBtn = document.getElementById("confirm-booking-btn");
      if (confirmBtn) {
        confirmBtn.addEventListener("click", function (e) {
          e.preventDefault();
        });
      }
    });
  }
});
