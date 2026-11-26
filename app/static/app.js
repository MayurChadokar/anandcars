document.addEventListener("DOMContentLoaded", () => {
  const mobile = document.querySelector("#mobile");
  if (mobile) mobile.addEventListener("input", () => { mobile.value = mobile.value.replace(/\D/g, "").slice(0, 10); });

  document.querySelectorAll(".brand-card").forEach((card, index) => {
    card.animate([{opacity: 0, transform: "translateY(24px)"}, {opacity: 1, transform: "translateY(0)"}],
      {duration: 500, delay: 120 + index * 90, easing: "cubic-bezier(.2,.7,.2,1)", fill: "both"});
  });
});

