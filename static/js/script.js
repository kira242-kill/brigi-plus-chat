
document.addEventListener("DOMContentLoaded", function () {

    // APERÇU DES IMAGES AVANT ENVOI

    const imageInputs = document.querySelectorAll('input[type="file"]');

    imageInputs.forEach(function (input) {

        input.addEventListener("change", function () {

            const file = input.files[0];

            if (!file) {
                return;
            }

            if (!file.type.startsWith("image/")) {
                alert("Veuillez sélectionner une image.");
                input.value = "";
                return;
            }

            let preview = input.parentElement.querySelector(".image-preview");

            if (!preview) {
                preview = document.createElement("img");
                preview.className = "image-preview";
                preview.style.maxWidth = "200px";
                preview.style.display = "block";
                preview.style.margin = "10px 0";

                input.insertAdjacentElement("afterend", preview);
            }

            const reader = new FileReader();

            reader.onload = function (event) {
                preview.src = event.target.result;
            };

            reader.readAsDataURL(file);
        });

    });

});
