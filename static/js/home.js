function openModal(button){

    document.getElementById(
        'selectedAmenity'
    ).value = button.dataset.amenity;

    document.getElementById(
        'selectedAmenityId'
    ).value = button.dataset.amenityId;

    const action = button.dataset.action;
    const eligibleMembers = JSON.parse(button.dataset.members || "[]");
    const options = document.querySelectorAll("[data-member-option]");
    let firstVisibleRadio = null;

    options.forEach(option => {
        const radio = option.querySelector('input[name="member"]');
        const visible = eligibleMembers.includes(option.dataset.memberName);

        option.hidden = !visible;
        radio.disabled = !visible;
        if (!visible) {
            radio.checked = false;
        } else if (firstVisibleRadio === null) {
            firstVisibleRadio = radio;
        }
    });

    if (firstVisibleRadio) {
        firstVisibleRadio.checked = true;
    }

    const emptyMessage = document.getElementById('noActiveMemberMessage');
    emptyMessage.textContent = action === "out"
        ? "No family members are currently checked in to this amenity."
        : "Everyone in your household is already checked in to this amenity.";
    emptyMessage.hidden = firstVisibleRadio !== null;
    document.getElementById('memberModalSubmit').disabled =
        firstVisibleRadio === null;

    document.getElementById('selectedAction').value = action;

    document.getElementById(
        'memberModal'
    ).style.display = "block";
}
function closeModal(){

    document.getElementById(
        'memberModal'
    ).style.display = "none";
}

function openProfile(){

    document
        .getElementById('profileSidebar')
        .classList.add('open');

    document
        .getElementById('sidebarOverlay')
        .classList.add('active');
}

function closeProfile(){

    document
        .getElementById('profileSidebar')
        .classList.remove('open');

    document
        .getElementById('sidebarOverlay')
        .classList.remove('active');
}

function toggleProfileEdit(show) {
    document.getElementById("profile-view").hidden = show;
    document.getElementById("profile-edit-form").hidden = !show;
    document.getElementById("profile-update-status").textContent = "";
    if (show) {
        document.getElementById("profile-mobile").focus();
    }
}

function addNewFamilyRow() {
    const row = document.createElement("div");
    row.className = "new-family-row";

    for (const [labelText, inputName, maxLength] of [
        ["Name", "new_member_name", "100"],
        ["Relationship", "new_relationship", "50"],
    ]) {
        const label = document.createElement("label");
        label.textContent = labelText;

        const input = document.createElement("input");
        input.type = "text";
        input.name = inputName;
        input.maxLength = Number(maxLength);

        label.appendChild(input);
        row.appendChild(label);
    }

    document.getElementById("new-family-members").appendChild(row);
}

function resetNewFamilyRows() {
    document.getElementById("new-family-members").replaceChildren();
    addNewFamilyRow();
}

function renderProfileFamilyMembers(members) {
    const familyView = document.getElementById("profile-family-view");
    const familyEditList = document.getElementById("profile-family-edit-list");
    familyView.replaceChildren();
    familyEditList.replaceChildren();

    if (members.length === 0) {
        const emptyView = document.createElement("li");
        emptyView.className = "profile-family-empty";
        emptyView.textContent = "No family members added.";
        familyView.appendChild(emptyView);

        const emptyEdit = document.createElement("p");
        emptyEdit.textContent = "No family members added.";
        familyEditList.appendChild(emptyEdit);
        return;
    }

    members.forEach((member, index) => {
        const description = member.relationship
            ? `${member.member_name}: ${member.relationship}`
            : member.member_name;

        const viewItem = document.createElement("li");
        viewItem.textContent = description;
        familyView.appendChild(viewItem);

        const editRow = document.createElement("div");
        editRow.className = "profile-family-edit-row";
        const memberText = document.createElement("span");
        memberText.textContent = description;
        editRow.appendChild(memberText);

        const removeLabel = document.createElement("label");
        const removeCheckbox = document.createElement("input");
        removeCheckbox.type = "checkbox";
        removeCheckbox.name = "remove_member";
        removeCheckbox.value = index;
        removeLabel.appendChild(removeCheckbox);
        removeLabel.append(" Remove");
        editRow.appendChild(removeLabel);

        const nameInput = document.createElement("input");
        nameInput.type = "hidden";
        nameInput.name = "family_member_name";
        nameInput.value = member.member_name;
        nameInput.defaultValue = member.member_name;
        editRow.appendChild(nameInput);

        const relationshipInput = document.createElement("input");
        relationshipInput.type = "hidden";
        relationshipInput.name = "family_member_relationship";
        relationshipInput.value = member.relationship || "";
        relationshipInput.defaultValue = member.relationship || "";
        editRow.appendChild(relationshipInput);

        familyEditList.appendChild(editRow);
    });
}

function cancelProfileEdit() {
    profileEditForm.reset();
    resetNewFamilyRows();
    toggleProfileEdit(false);
}

const profileEditForm = document.getElementById("profile-edit-form");
if (profileEditForm) {
    document.getElementById("add-family-row").addEventListener("click", addNewFamilyRow);

    profileEditForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const saveButton = document.getElementById("save-profile");
        const status = document.getElementById("profile-update-status");
        saveButton.disabled = true;
        status.textContent = "Saving...";

        try {
            const response = await fetch(profileEditForm.action, {
                method: "POST",
                body: new FormData(profileEditForm),
                headers: { "Accept": "application/json" },
            });
            const result = await response.json().catch(() => ({}));
            if (!response.ok) {
                throw new Error(result.error || "Profile could not be saved.");
            }

            document.getElementById("profile-mobile-display").textContent =
                `📱${result.mobile}`;
            const mobileInput = document.getElementById("profile-mobile");
            mobileInput.value = result.mobile;
            mobileInput.defaultValue = result.mobile;
            renderProfileFamilyMembers(result.family_members);

            resetNewFamilyRows();
            toggleProfileEdit(false);
            status.textContent = result.message;
        } catch (error) {
            status.textContent = error.message;
        } finally {
            saveButton.disabled = false;
        }
    });
}

