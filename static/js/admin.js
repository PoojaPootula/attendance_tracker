function showSection(name) {
    document.querySelectorAll(".admin-section").forEach((section) => {
        section.style.display = "none";
    });

    document.querySelectorAll("[data-section]").forEach((card) => {
        const isSelected = card.dataset.section === name;
        card.classList.toggle("is-selected", isSelected);
        if (isSelected) {
            card.setAttribute("aria-current", "location");
        } else {
            card.removeAttribute("aria-current");
        }
    });

    const section = document.getElementById(name + "-section");
    if (section) {
        section.style.display = "block";
    }
}

function toggleCustomAttendanceDates() {
    const isCustom = document.getElementById("attendance-period").value === "custom";
    const dateFields = document.getElementById("custom-attendance-dates");
    dateFields.style.display = isCustom ? "flex" : "none";
    document.getElementById("attendance-start-date").required = isCustom;
    document.getElementById("attendance-end-date").required = isCustom;
}

const initialSection = window.location.hash.slice(1);
if (initialSection.endsWith("-section")) {
    showSection(initialSection.slice(0, -"-section".length));
} else if (document.querySelector(".announcement-error")) {
    showSection("announcements");
}
toggleCustomAttendanceDates();
