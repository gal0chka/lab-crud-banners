"use strict";

const byId = (id) => document.getElementById(id);
const apiBase = document.querySelector('meta[name="api-base"]').content.replace(/\/$/, "");
const bannerList = byId("banner-list");
const catalogStatus = byId("catalog-status");
const catalogFeedback = byId("catalog-feedback");
const bannerTemplate = byId("banner-template");
const newBannerButton = byId("new-banner");
const retryButton = byId("retry-banners");

const bannerDialog = byId("banner-dialog");
const bannerForm = byId("banner-form");
const fields = bannerForm.elements;
const formFeedback = byId("form-feedback");
const cancelBanner = byId("cancel-banner");
const saveBanner = byId("save-banner");
const deleteDialog = byId("delete-dialog");
const deleteFeedback = byId("delete-feedback");
const cancelDelete = byId("cancel-delete");
const confirmDelete = byId("confirm-delete");
const maxKopecks = 9223372036854775807n;
const numberFormat = new Intl.NumberFormat("ru-RU");
let editingId = null;
let deletingId = null;

async function requestBanners(method = "GET", id = null, body) {
    const url = `${apiBase}/api/banners${id === null ? "" : `/${id}`}`;
    const options = { method, headers: { Accept: "application/json" } };
    if (body !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = body;
    }

    let response;
    try {
        response = await fetch(url, options);
    } catch {
        throw new Error("Проверьте, запущен ли сервер.");
    }
    if (response.status === 204) {
        return null;
    }
    const data = await response.json().catch(() => null);
    if (!response.ok) {
        throw new Error(data?.details?.join(" ") || data?.error || `Ошибка сервера (${response.status}).`);
    }
    if (data === null) {
        throw new Error("Сервер вернул ответ в неожиданном формате.");
    }
    return data;
}

function createBannerCard(banner, managed = false) {
    const card = bannerTemplate.content.cloneNode(true);
    card.querySelector(".banner-title").textContent = banner.title;
    card.querySelector(".product-name").textContent = banner.product_name;
    card.querySelector(".final-price").textContent = banner.final_price_text;

    if (banner.discount_percent !== null) {
        const originalPrice = card.querySelector(".original-price");
        originalPrice.textContent = banner.price_text;
        originalPrice.hidden = false;

        const discount = card.querySelector(".discount");
        discount.textContent = `−${banner.discount_percent}%`;
        discount.hidden = false;
    }

    if (managed) {
        const state = card.querySelector(".banner-state");
        state.textContent = banner.is_active ? "Активен" : "Выключен";
        state.classList.toggle("inactive", !banner.is_active);
        state.hidden = false;
        const actions = card.querySelector(".banner-actions");
        actions.hidden = false;
        const edit = actions.querySelector(".edit-banner");
        const remove = actions.querySelector(".delete-banner");
        edit.setAttribute("aria-label", `Изменить: ${banner.title}`);
        remove.setAttribute("aria-label", `Удалить: ${banner.title}`);
        edit.addEventListener("click", () => openBannerForm(banner.id_text));
        remove.addEventListener("click", () => openDeleteForm(banner));
    }

    return card;
}

async function loadBanners(message = "") {
    catalogFeedback.textContent = message;
    catalogStatus.hidden = false;
    catalogStatus.textContent = "Загружаем баннеры…";
    retryButton.hidden = true;
    bannerList.hidden = true;
    bannerList.setAttribute("aria-busy", "true");
    newBannerButton.disabled = true;
    try {
        const banners = await requestBanners();
        const cards = document.createDocumentFragment();
        for (const banner of banners) {
            cards.append(createBannerCard(banner, true));
        }
        bannerList.replaceChildren(cards);
        bannerList.hidden = banners.length === 0;
        catalogStatus.textContent = "Баннеров пока нет.";
        catalogStatus.hidden = banners.length > 0;
    } catch (error) {
        catalogStatus.textContent = `Не удалось загрузить баннеры. ${error.message}`;
        retryButton.hidden = false;
    } finally {
        bannerList.setAttribute("aria-busy", "false");
        newBannerButton.disabled = false;
    }
}

function priceInKopecks() {
    const match = fields.price.value.trim().match(/^(\d{1,17})(?:[,.](\d{1,2}))?$/);
    if (!match) {
        return null;
    }
    const kopecks = BigInt(match[1]) * 100n + BigInt((match[2] || "").padEnd(2, "0"));
    return kopecks <= maxKopecks ? kopecks : null;
}

function discountValue() {
    if (!fields.discount_enabled.checked || fields.discount_percent.value === "") {
        return null;
    }
    return fields.discount_percent.valueAsNumber;
}

function formatPreviewPrice(kopecks) {
    const rubles = numberFormat.format(kopecks / 100n);
    const cents = kopecks % 100n;
    return cents ? `${rubles},${String(cents).padStart(2, "0")} ₽` : `${rubles} ₽`;
}

function updatePreview() {
    byId("discount-field").hidden = !fields.discount_enabled.checked;
    fields.discount_percent.disabled = !fields.discount_enabled.checked;
    const price = priceInKopecks();
    const discount = discountValue();
    const appliedDiscount = Number.isInteger(discount) && discount > 0 && discount <= 100
        ? discount : null;
    const banner = {
        title: fields.title.value.trim() || "Заголовок баннера",
        product_name: fields.product_name.value.trim() || "Название товара",
        final_price_text: "—",
        discount_percent: null,
    };
    if (price !== null) {
        const finalPrice = (price * BigInt(100 - (appliedDiscount ?? 0)) + 50n) / 100n;
        banner.price_text = formatPreviewPrice(price);
        banner.final_price_text = formatPreviewPrice(finalPrice);
        banner.discount_percent = appliedDiscount;
    }
    byId("banner-preview").replaceChildren(createBannerCard(banner));
}

function setFormBusy(busy) {
    byId("banner-fields").disabled = busy;
    saveBanner.disabled = busy;
    cancelBanner.disabled = busy;
}

async function openBannerForm(id = null) {
    editingId = id;
    bannerForm.reset();
    byId("form-heading").textContent = id === null ? "Новый баннер" : "Изменить баннер";
    formFeedback.textContent = id === null ? "" : "Загружаем баннер…";
    setFormBusy(id !== null);
    updatePreview();
    bannerDialog.showModal();
    if (id === null) {
        return;
    }

    try {
        const banner = await requestBanners("GET", id);
        fields.title.value = banner.title;
        fields.product_name.value = banner.product_name;
        fields.price.value = banner.price_text.replace(/[\s₽]/g, "");
        fields.discount_enabled.checked = banner.discount_percent !== null;
        fields.discount_percent.value = banner.discount_percent ?? "";
        fields.is_active.checked = banner.is_active;
        formFeedback.textContent = "";
        setFormBusy(false);
        updatePreview();
        fields.title.focus();
    } catch (error) {
        formFeedback.textContent = error.message;
        cancelBanner.disabled = false;
        cancelBanner.focus();
    }
}

bannerForm.addEventListener("input", updatePreview);
bannerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const price = priceInKopecks();
    if (price === null) {
        formFeedback.textContent = "Укажите цену в рублях с точностью до двух знаков после запятой.";
        fields.price.focus();
        return;
    }
    const creating = editingId === null;
    // Keep the validated BigInt price as a JSON integer without converting it to Number.
    const body = `{
        "title": ${JSON.stringify(fields.title.value)},
        "product_name": ${JSON.stringify(fields.product_name.value)},
        "price_kopecks": ${price},
        "discount_percent": ${JSON.stringify(discountValue())},
        "is_active": ${fields.is_active.checked}
    }`;
    setFormBusy(true);
    formFeedback.textContent = "Сохраняем баннер…";
    try {
        await requestBanners(creating ? "POST" : "PUT", editingId, body);
        bannerDialog.close();
        await loadBanners(creating ? "Баннер добавлен." : "Баннер обновлён.");
        newBannerButton.focus();
    } catch (error) {
        formFeedback.textContent = error.message;
    } finally {
        setFormBusy(false);
    }
});

function openDeleteForm(banner) {
    deletingId = banner.id_text;
    byId("delete-description").textContent = `«${banner.title}» будет удалён из списка.`;
    deleteFeedback.textContent = "";
    deleteDialog.showModal();
}

byId("delete-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    confirmDelete.disabled = true;
    cancelDelete.disabled = true;
    deleteFeedback.textContent = "Удаляем баннер…";
    try {
        await requestBanners("DELETE", deletingId);
        deleteDialog.close();
        await loadBanners("Баннер удалён.");
        newBannerButton.focus();
    } catch (error) {
        deleteFeedback.textContent = error.message;
    } finally {
        confirmDelete.disabled = false;
        cancelDelete.disabled = false;
    }
});

newBannerButton.addEventListener("click", () => openBannerForm());
retryButton.addEventListener("click", () => loadBanners());
cancelBanner.addEventListener("click", () => bannerDialog.close());
cancelDelete.addEventListener("click", () => deleteDialog.close());
bannerDialog.addEventListener("cancel", (event) => {
    if (cancelBanner.disabled) {
        event.preventDefault();
    }
});
deleteDialog.addEventListener("cancel", (event) => {
    if (cancelDelete.disabled) {
        event.preventDefault();
    }
});

loadBanners();
