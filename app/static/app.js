document.addEventListener("DOMContentLoaded", () => {
  const mobile = document.querySelector("#mobile");
  if (mobile) mobile.addEventListener("input", () => { mobile.value = mobile.value.replace(/\D/g, "").slice(0, 10); });

  document.querySelectorAll(".brand-card").forEach((card, index) => {
    card.animate([{opacity: 0, transform: "translateY(24px)"}, {opacity: 1, transform: "translateY(0)"}],
      {duration: 500, delay: 120 + index * 90, easing: "cubic-bezier(.2,.7,.2,1)", fill: "both"});
  });

  const crmViews = document.querySelectorAll("[data-crm-view]");
  const crmNav = document.querySelectorAll("[data-crm-nav]");
  if (crmViews.length && crmNav.length) {
    const showCrmView = (name) => {
      const valid = [...crmViews].some((view) => view.dataset.crmView === name);
      const selected = valid ? name : "dashboard";
      crmViews.forEach((view) => view.classList.toggle("active", view.dataset.crmView === selected));
      crmNav.forEach((link) => link.classList.toggle("active", link.dataset.crmNav === selected));
    };
    const showHashView = () => showCrmView(location.hash.replace("#", "") || "dashboard");
    crmNav.forEach((link) => link.addEventListener("click", () => showCrmView(link.dataset.crmNav)));
    window.addEventListener("hashchange", showHashView);
    showHashView();
  }

  const otpButton = document.querySelector("#send-sales-otp");
  const salesReference = document.querySelector("#sales_reference_mobile");
  const otpStatus = document.querySelector("#otp-status");
  if (otpButton && salesReference && otpStatus) {
    otpButton.addEventListener("click", async () => {
      if (!salesReference.value) {
        otpStatus.textContent = "Please enter the Sales Reference mobile number first.";
        return;
      }
      otpButton.disabled = true;
      otpButton.textContent = "Sending…";
      const body = new FormData();
      body.append("sales_reference_mobile", salesReference.value);
      try {
        const response = await fetch("/api/sales-reference/send-otp", {method: "POST", body});
        const result = await response.json();
        otpStatus.textContent = result.debug_otp ? `${result.message} Test OTP: ${result.debug_otp}` : result.message;
        otpStatus.className = result.ok ? "otp-success" : "otp-error";
      } catch (_) {
        otpStatus.textContent = "OTP request failed. Please try again.";
        otpStatus.className = "otp-error";
      } finally {
        otpButton.disabled = false;
        otpButton.textContent = "Send OTP";
      }
    });
    salesReference.addEventListener("input", () => {
      salesReference.value = salesReference.value.replace(/\D/g, "").slice(0, 10);
      document.querySelector("#sales_otp").value = "";
      otpStatus.textContent = "Click Send OTP to verify this mobile number.";
      otpStatus.className = "";
    });
  }
});

