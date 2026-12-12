document.addEventListener("DOMContentLoaded", function () {
  var selectedSlot = "";
  var trigger = document.getElementById("slot-trigger");
  var options = document.querySelectorAll(".slot-option");
  options.forEach(function (opt) {
    opt.addEventListener("click", function () {
      options.forEach(function (o) { o.classList.remove("selected"); });
      opt.classList.add("selected");
      selectedSlot = opt.getAttribute("data-value") || opt.textContent.trim();
      if (trigger) {
        trigger.textContent = selectedSlot;
      }
    });
  });

  var continueBtn = document.getElementById("continue-btn");
  var stage = document.getElementById("booking-stage");
  if (continueBtn && stage) {
    continueBtn.addEventListener("click", function () {
      var nameVal = (document.getElementById("p-name") || {}).value || "Guest";
      var phoneVal = (document.getElementById("p-phone") || {}).value || "Not provided";
      var slotVal = selectedSlot || "Not selected";
      stage.innerHTML =
        "<h2>Review your booking</h2>" +
        "<p>Please check your appointment summary below before confirming.</p>" +
        "<p><strong>Clinic:</strong> Lab Dental Care</p>" +
        "<p><strong>Patient:</strong> " + nameVal + "</p>" +
        "<p><strong>Phone:</strong> " + phoneVal + "</p>" +
        "<p><strong>Selected slot:</strong> " + slotVal + "</p>" +
        "<div style=\"margin-top:1rem;\">" +
        "<button type=\"button\" class=\"btn\" id=\"confirm-booking-btn\">Confirm booking</button>" +
        "</div>";
      var confirmBtn = document.getElementById("confirm-booking-btn");
      if (confirmBtn) {
        confirmBtn.addEventListener("click", function (ev) {
          ev.preventDefault();
        });
      }
    });
  }
});
