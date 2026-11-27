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

  const menuToggle = document.querySelector("#admin-menu-toggle");
  const adminSidebar = document.querySelector(".admin-sidebar");
  const sidebarBackdrop = document.querySelector("#sidebar-backdrop");
  if (menuToggle && adminSidebar && sidebarBackdrop) {
    const closeMenu = () => {
      document.body.classList.remove("admin-menu-open");
      menuToggle.setAttribute("aria-expanded", "false");
    };
    menuToggle.addEventListener("click", () => {
      const open = document.body.classList.toggle("admin-menu-open");
      menuToggle.setAttribute("aria-expanded", String(open));
    });
    sidebarBackdrop.addEventListener("click", closeMenu);
    adminSidebar.querySelectorAll("a").forEach((link) => link.addEventListener("click", closeMenu));
    window.addEventListener("keydown", (event) => { if (event.key === "Escape") closeMenu(); });
  }
});
