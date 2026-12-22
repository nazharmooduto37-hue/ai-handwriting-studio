/* AI 手写工坊 front-end */
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const DRAFT_KEY = "ai-handwriting-studio-draft-v1";
  const SAMPLE_PROMPT = "以《秋天的傍晚》为题，写一篇记叙散文，从一件生活小事写起，写出自己的感受。";

  const state = {
    status: null,
    fonts: [],
    papers: [],
    presentations: [],
    inks: [],
    lengths: [],
    tones: [],
    chips: [],
    presets: {},
    settings: { engine: "local", base_url: "", api_key: "", model: "" },
    selectedFont: "yozai",
    selectedPaper: "lined",
    selectedPresentation: "photo",
    inkHex: "#1f2d4d",
    length: "medium",
    neatness: 76,
    positionMessiness: 28,
    strokeMessiness: 28,
    correctionRate: 3,
    typoRate: 0,
    wordSpacing: 6,
    dpi: 300,
    workshopChars: [],
    glyphCells: [],
    workshopBuilt: false,
    busy: false,
    current: null,
    lastAutoTitle: "",
    toastTimer: null,
    loadingTimer: null,
  };

  const el = {
    enginePill: $("#enginePill"),
    enginePillText: $("#enginePillText"),
    historyBtn: $("#historyBtn"),
    settingsBtn: $("#settingsBtn"),
    helpBtn: $("#helpBtn"),
    quitBtn: $("#quitBtn"),
    aiCollapseBtn: $("#aiCollapseBtn"),
    aiCardBody: $("#aiCardBody"),
    promptInput: $("#promptInput"),
    genreChips: $("#genreChips"),
    lengthSeg: $("#lengthSeg"),
    toneSelect: $("#toneSelect"),
    aiWriteBtn: $("#aiWriteBtn"),
    polishBtn: $("#polishBtn"),
    expandBtn: $("#expandBtn"),
    aiHint: $("#aiHint"),
    aiHintText: $("#aiHintText"),
    titleInput: $("#titleInput"),
    textInput: $("#textInput"),
    signatureInput: $("#signatureInput"),
    charCount: $("#charCount"),
    fontGrid: $("#fontGrid"),
    fontDesc: $("#fontDesc"),
    paperGrid: $("#paperGrid"),
    presentationSeg: $("#presentationSeg"),
    presentationDesc: $("#presentationDesc"),
    inkRow: $("#inkRow"),
    inkName: $("#inkName"),
    neatSeg: $("#neatSeg"),
    neatnessLabel: $("#neatnessLabel"),
    fontSizeRange: $("#fontSizeRange"),
    fontSizeVal: $("#fontSizeVal"),
    lineSpacingRange: $("#lineSpacingRange"),
    lineSpacingVal: $("#lineSpacingVal"),
    lineSpacingField: $("#lineSpacingField"),
    indentChk: $("#indentChk"),
    pageNumberChk: $("#pageNumberChk"),
    renderBtn: $("#renderBtn"),
    previewSub: $("#previewSub"),
    previewEmpty: $("#previewEmpty"),
    previewContent: $("#previewContent"),
    previewActions: $("#previewActions"),
    previewStage: $("#previewStage"),
    resultBar: $("#resultBar"),
    pagesContainer: $("#pagesContainer"),
    downloadPdfBtn: $("#downloadPdfBtn"),
    downloadZipBtn: $("#downloadZipBtn"),
    openFolderBtn: $("#openFolderBtn"),
    sampleImage: $("#sampleImage"),
    toast: $("#toast"),
    loadingOverlay: $("#loadingOverlay"),
    loadingTitle: $("#loadingTitle"),
    loadingText: $("#loadingText"),
    loadingNote: $("#loadingNote"),
    settingsDialog: $("#settingsDialog"),
    settingsForm: $("#settingsForm"),
    externalFields: $("#externalFields"),
    presetRow: $("#presetRow"),
    baseUrlInput: $("#baseUrlInput"),
    modelInput: $("#modelInput"),
    apiKeyInput: $("#apiKeyInput"),
    presetNote: $("#presetNote"),
    localModelState: $("#localModelState"),
    saveSettingsBtn: $("#saveSettingsBtn"),
    historyDialog: $("#historyDialog"),
    historyList: $("#historyList"),
    historyCloseBtn: $("#historyCloseBtn"),
    helpDialog: $("#helpDialog"),
    helpCloseBtn: $("#helpCloseBtn"),
    helpOkBtn: $("#helpOkBtn"),
    fontWorkshopBtn: $("#fontWorkshopBtn"),
    uploadDocBtn: $("#uploadDocBtn"),
    docFileInput: $("#docFileInput"),
    docDropZone: $("#docDropZone"),
    docStatus: $("#docStatus"),
    fontFileInput: $("#fontFileInput"),
    uploadFontBtn: $("#uploadFontBtn"),
    openFontWorkshopBtn: $("#openFontWorkshopBtn"),
    paperFileInput: $("#paperFileInput"),
    uploadPaperBtn: $("#uploadPaperBtn"),
    positionRange: $("#positionRange"),
    positionVal: $("#positionVal"),
    strokeRange: $("#strokeRange"),
    strokeVal: $("#strokeVal"),
    correctionRange: $("#correctionRange"),
    correctionVal: $("#correctionVal"),
    typoRange: $("#typoRange"),
    typoVal: $("#typoVal"),
    wordSpacingRange: $("#wordSpacingRange"),
    wordSpacingVal: $("#wordSpacingVal"),
    dpiSeg: $("#dpiSeg"),
    dpiVal: $("#dpiVal"),
    fontDialog: $("#fontDialog"),
    fontDialogCloseBtn: $("#fontDialogCloseBtn"),
    fontCancelBtn: $("#fontCancelBtn"),
    glyphGrid: $("#glyphGrid"),
    glyphCount: $("#glyphCount"),
    glyphClearBtn: $("#glyphClearBtn"),
    personalFontName: $("#personalFontName"),
    personalBaseFont: $("#personalBaseFont"),
    savePersonalFontBtn: $("#savePersonalFontBtn"),
    myFontList: $("#myFontList"),
    workshopImportBtn: $("#workshopImportBtn"),
    workshopFontInput: $("#workshopFontInput"),
  };

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  async function request(url, options = {}) {
    const opts = { ...options };
    if (opts.body && typeof opts.body !== "string" && !(opts.body instanceof FormData)) {
      opts.headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
      opts.body = JSON.stringify(opts.body);
    }
    if (opts.body instanceof FormData) {
      opts.headers = { ...(opts.headers || {}) };
    }
    let response;
    try {
      response = await fetch(url, opts);
    } catch (err) {
      throw new Error("连接本地服务没有成功，请确认程序仍在运行。");
    }
    let data = null;
    try { data = await response.json(); } catch (err) { data = null; }
    if (!response.ok || !data || data.ok === false) {
      const message = (data && (data.error || data.message)) || `请求没有成功（${response.status}）`;
      throw new Error(message);
    }
    return data;
  }

  function toast(message, type = "info") {
    window.clearTimeout(state.toastTimer);
    el.toast.textContent = message;
    el.toast.className = "toast show" + (type === "error" ? " error" : type === "success" ? " success" : "");
    state.toastTimer = window.setTimeout(() => {
      el.toast.className = "toast";
    }, type === "error" ? 4200 : 2800);
  }

  function setHint(text, tone = "") {
    el.aiHintText.textContent = text;
    el.aiHint.className = "ai-hint" + (tone === "warm" ? " warm" : tone === "error" ? " error" : "");
  }

  function engineLabel() {
    if (state.settings.engine === "external") {
      return state.settings.model || "外部 AI";
    }
    return "本地 AI · 免费";
  }

  function refreshEngineUI() {
    const external = state.settings.engine === "external";
    el.enginePill.classList.toggle("external", external);
    el.enginePillText.textContent = external ? `外部 AI · ${state.settings.model || "未设置"}` : "本地 AI · 免费";
    updateAiHint();
  }

  function updateAiHint() {
    const info = (state.status && state.status.local_ai) || {};
    if (state.settings.engine === "external") {
      setHint(`外部接口：${state.settings.model || "未设置模型"} · ${state.settings.base_url || "未设置地址"}`, "warm");
      return;
    }
    if (!info.available) {
      setHint("本地模型文件缺失，可点右上角“AI 引擎”改用外部接口。", "error");
    } else if (state.status.local_ai.loaded) {
      setHint("本地 Qwen2.5-1.5B 已就绪 · 不联网 · 无调用费");
    } else if (state.status.local_ai.loading) {
      setHint("本地 Qwen2.5-1.5B 正在载入内存，稍等几秒即可开始…", "warm");
    } else {
      setHint("本地 Qwen2.5-1.5B 已部署 · 首次生成时会自动载入 · 无调用费");
    }
  }

  function renderChips() {
    el.genreChips.innerHTML = state.chips.map((chip) =>
      `<button type="button" class="chip" data-prompt="${esc(chip.prompt)}">${esc(chip.label)}</button>`
    ).join("");
    $$(".chip", el.genreChips).forEach((btn) => {
      btn.addEventListener("click", () => {
        el.promptInput.value = btn.dataset.prompt || "";
        $$(".chip", el.genreChips).forEach((b) => b.classList.toggle("active", b === btn));
        el.promptInput.focus();
        saveDraft();
      });
    });
  }

  function renderLengths() {
    el.lengthSeg.innerHTML = state.lengths.map((item) =>
      `<button type="button" data-length="${esc(item.id)}" title="${esc(item.hint)}">${esc(item.label)}</button>`
    ).join("");
    $$("button", el.lengthSeg).forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.length === state.length);
      btn.addEventListener("click", () => {
        state.length = btn.dataset.length;
        $$("button", el.lengthSeg).forEach((b) => b.classList.toggle("active", b === btn));
        saveDraft();
      });
    });
  }

  function renderTones() {
    el.toneSelect.innerHTML = state.tones.map((tone) =>
      `<option value="${esc(tone)}">${esc(tone)}</option>`
    ).join("");
  }

  function renderFonts() {
    el.fontGrid.innerHTML = state.fonts.map((font) => {
      const sample = font.sample_url || `/static/font-samples/${encodeURIComponent(font.id)}.png`;
      const tag = font.kind === "personal" ? "我的" : font.kind === "custom" ? "上传" : "";
      return `<button type="button" class="font-card${font.kind === "builtin" ? "" : " user-font"}" data-id="${esc(font.id)}" title="${esc(font.desc)}">
        <span class="font-sample-wrap"><img src="${esc(sample)}" alt="" onerror="this.style.display='none'">${tag ? `<i class="font-owner-tag">${tag}</i>` : ""}</span>
        <span class="font-name">${esc(font.name)}</span>
        <span class="font-desc">${esc(font.desc)}</span>
      </button>`;
    }).join("");
    $$(".font-card", el.fontGrid).forEach((btn) => {
      btn.addEventListener("click", () => selectFont(btn.dataset.id));
    });
    if (!state.fonts.some((f) => f.id === state.selectedFont)) {
      state.selectedFont = state.fonts[0] ? state.fonts[0].id : "yozai";
    }
    selectFont(state.selectedFont, false);
  }

  function selectFont(fontId, persist = true) {
    state.selectedFont = fontId;
    $$(".font-card", el.fontGrid).forEach((b) => b.classList.toggle("active", b.dataset.id === fontId));
    const font = state.fonts.find((f) => f.id === fontId);
    el.fontDesc.textContent = font ? font.desc : "";
    if (persist) saveDraft();
  }

  function replaceFonts(fonts) {
    state.fonts = fonts || [];
    if (!state.fonts.some((f) => f.id === state.selectedFont)) {
      state.selectedFont = state.fonts[0] ? state.fonts[0].id : "yozai";
    }
    renderFonts();
  }

  function renderPapers() {
    el.paperGrid.innerHTML = state.papers.map((paper) => {
      const thumb = paper.thumb_url || `/static/paper-thumbs/${encodeURIComponent(paper.id)}.jpg`;
      return `<button type="button" class="paper-card" data-id="${esc(paper.id)}" title="${esc(paper.desc)}">
        <span class="paper-swatch" style="background-image:url('${esc(thumb)}')"></span>
        <span class="paper-name">${esc(paper.name)}</span>
        <span class="paper-desc">${esc(paper.desc)}</span>
      </button>`;
    }).join("");
    $$(".paper-card", el.paperGrid).forEach((btn) => {
      btn.addEventListener("click", () => selectPaper(btn.dataset.id));
    });
    if (!state.papers.some((p) => p.id === state.selectedPaper)) {
      state.selectedPaper = state.papers[0] ? state.papers[0].id : "lined";
    }
    selectPaper(state.selectedPaper, false);
  }

  function selectPaper(paperId, persist = true) {
    state.selectedPaper = paperId;
    $$(".paper-card", el.paperGrid).forEach((b) => b.classList.toggle("active", b.dataset.id === paperId));
    const isGrid = paperId === "grid";
    el.lineSpacingField.classList.toggle("is-disabled", isGrid);
    el.lineSpacingField.title = isGrid ? "方格稿纸会按字格自动排布，无需设置行距" : "";
    if (isGrid) {
      el.lineSpacingVal.textContent = "自动";
    } else {
      el.lineSpacingVal.textContent = el.lineSpacingRange.value;
    }
    if (persist) saveDraft();
  }

  function renderPresentations() {
    if (!state.presentations.length) {
      state.presentations = [
        { id: "photo", name: "桌面实拍", desc: "木桌上的纸张 · 自然光影与角度" },
        { id: "scan", name: "扫描纸面", desc: "边缘到边缘的真实纸张质感 · 适合打印" },
      ];
    }
    el.presentationSeg.innerHTML = state.presentations.map((item) =>
      `<button type="button" data-presentation="${esc(item.id)}" title="${esc(item.desc)}">${esc(item.name)}</button>`
    ).join("");
    $$("button", el.presentationSeg).forEach((btn) => {
      btn.addEventListener("click", () => selectPresentation(btn.dataset.presentation));
    });
    if (!state.presentations.some((p) => p.id === state.selectedPresentation)) {
      state.selectedPresentation = state.presentations[0] ? state.presentations[0].id : "photo";
    }
    selectPresentation(state.selectedPresentation, false);
  }

  function selectPresentation(presentationId, persist = true) {
    state.selectedPresentation = presentationId;
    $$("button", el.presentationSeg).forEach((b) => b.classList.toggle("active", b.dataset.presentation === presentationId));
    const item = state.presentations.find((p) => p.id === presentationId);
    el.presentationDesc.textContent = item ? item.desc : "";
    if (persist) saveDraft();
  }

  function renderInks() {
    const options = state.inks.map((ink) =>
      `<button type="button" class="ink-dot" data-hex="${esc(ink.hex)}" data-name="${esc(ink.name)}" title="${esc(ink.name)}墨水">
        <span style="background:${esc(ink.hex)}"></span>
      </button>`
    ).join("");
    el.inkRow.innerHTML = options + `<label class="ink-custom" title="自定义墨水颜色">
        <input type="color" id="customInk" value="${esc(state.inkHex)}">
        <span>自定义</span>
      </label>`;
    $$(".ink-dot", el.inkRow).forEach((btn) => {
      btn.addEventListener("click", () => setInk(btn.dataset.hex, btn.dataset.name + "墨水"));
    });
    const custom = $("#customInk", el.inkRow);
    custom.addEventListener("input", () => setInk(custom.value, "自定义墨水"));
    setInk(state.inkHex, currentInkName(), false);
  }

  function currentInkName() {
    const found = state.inks.find((ink) => ink.hex.toLowerCase() === String(state.inkHex).toLowerCase());
    return found ? found.name + "墨水" : "自定义墨水";
  }

  function setInk(hex, name, persist = true) {
    state.inkHex = hex;
    el.inkName.textContent = name || "自定义墨水";
    $$(".ink-dot", el.inkRow).forEach((b) => b.classList.toggle("active", b.dataset.hex.toLowerCase() === String(hex).toLowerCase()));
    const custom = $("#customInk", el.inkRow);
    if (custom && /^#[0-9a-fA-F]{6}$/.test(hex)) custom.value = hex;
    if (persist) saveDraft();
  }

  const NEAT_PRESETS = {
    90: { pos: 6, stroke: 6, label: "工整 · 稳稳当当" },
    76: { pos: 28, stroke: 28, label: "自然 · 轻微手写起伏" },
    48: { pos: 60, stroke: 64, label: "随性 · 明显的手写起伏" },
  };

  function updateMessinessUI() {
    const activeNeat = Object.keys(NEAT_PRESETS).find((key) => {
      const preset = NEAT_PRESETS[key];
      return Number(state.positionMessiness) === preset.pos && Number(state.strokeMessiness) === preset.stroke;
    });
    $$("button", el.neatSeg).forEach((b) => b.classList.toggle("active", Number(b.dataset.neat) === Number(activeNeat)));
    el.neatnessLabel.textContent = activeNeat
      ? NEAT_PRESETS[activeNeat].label
      : `自定义 · 位置 ${state.positionMessiness}% / 笔画 ${state.strokeMessiness}%`;
    el.positionRange.value = state.positionMessiness;
    el.positionVal.textContent = `${state.positionMessiness}%`;
    el.strokeRange.value = state.strokeMessiness;
    el.strokeVal.textContent = `${state.strokeMessiness}%`;
  }

  function selectNeatness(value, persist = true, applyPreset = true) {
    state.neatness = Number(value);
    if (applyPreset) {
      const preset = NEAT_PRESETS[state.neatness];
      if (preset) {
        state.positionMessiness = preset.pos;
        state.strokeMessiness = preset.stroke;
      }
    }
    updateMessinessUI();
    if (persist) saveDraft();
  }

  function syncAdvancedUI() {
    el.correctionRange.value = state.correctionRate;
    el.correctionVal.textContent = `${state.correctionRate}%`;
    el.typoRange.value = state.typoRate;
    el.typoVal.textContent = `${state.typoRate}%`;
    el.wordSpacingRange.value = state.wordSpacing;
    el.wordSpacingVal.textContent = String(state.wordSpacing);
    $$("button", el.dpiSeg).forEach((b) => b.classList.toggle("active", Number(b.dataset.dpi) === Number(state.dpi)));
    el.dpiVal.textContent = `${state.dpi} DPI`;
    updateMessinessUI();
  }

  function updateCharCount() {
    const count = (el.textInput.value || "").replace(/\s/g, "").length;
    el.charCount.textContent = `${count} 字`;
  }

  function collectDraft() {
    return {
      prompt: el.promptInput.value,
      title: el.titleInput.value,
      text: el.textInput.value,
      signature: el.signatureInput.value,
      selectedFont: state.selectedFont,
      selectedPaper: state.selectedPaper,
      selectedPresentation: state.selectedPresentation,
      inkHex: state.inkHex,
      length: state.length,
      tone: el.toneSelect.value,
      neatness: state.neatness,
      positionMessiness: state.positionMessiness,
      strokeMessiness: state.strokeMessiness,
      correctionRate: state.correctionRate,
      typoRate: state.typoRate,
      wordSpacing: state.wordSpacing,
      dpi: state.dpi,
      fontSize: Number(el.fontSizeRange.value),
      lineSpacing: Number(el.lineSpacingRange.value),
      indent: el.indentChk.checked,
      showPageNumbers: el.pageNumberChk.checked,
      lastAutoTitle: state.lastAutoTitle,
    };
  }

  let draftTimer = null;
  function saveDraft() {
    window.clearTimeout(draftTimer);
    draftTimer = window.setTimeout(() => {
      try { localStorage.setItem(DRAFT_KEY, JSON.stringify(collectDraft())); } catch (err) { /* ignore quota */ }
    }, 180);
  }

  function loadDraft() {
    try {
      const raw = localStorage.getItem(DRAFT_KEY);
      if (!raw) return null;
      const data = JSON.parse(raw);
      return data && typeof data === "object" ? data : null;
    } catch (err) {
      return null;
    }
  }

  function applyDraft(draft) {
    if (!draft) {
      el.promptInput.value = (state.chips[0] && state.chips[0].prompt) || SAMPLE_PROMPT;
      return;
    }
    if (typeof draft.prompt === "string") el.promptInput.value = draft.prompt;
    if (typeof draft.title === "string") el.titleInput.value = draft.title;
    if (typeof draft.text === "string") el.textInput.value = draft.text;
    if (typeof draft.signature === "string") el.signatureInput.value = draft.signature;
    if (typeof draft.inkHex === "string" && /^#[0-9a-fA-F]{6}$/.test(draft.inkHex)) state.inkHex = draft.inkHex;
    if (state.fonts.some((f) => f.id === draft.selectedFont)) state.selectedFont = draft.selectedFont;
    if (state.papers.some((p) => p.id === draft.selectedPaper)) state.selectedPaper = draft.selectedPaper;
    if (state.presentations.some((p) => p.id === draft.selectedPresentation)) state.selectedPresentation = draft.selectedPresentation;
    if (state.lengths.some((item) => item.id === draft.length)) state.length = draft.length;
    if (typeof draft.tone === "string" && state.tones.includes(draft.tone)) el.toneSelect.value = draft.tone;
    if (typeof draft.lastAutoTitle === "string") state.lastAutoTitle = draft.lastAutoTitle;
    if (Number.isFinite(Number(draft.neatness))) state.neatness = Number(draft.neatness);
    if (Number.isFinite(Number(draft.positionMessiness))) state.positionMessiness = Math.min(100, Math.max(0, Math.round(Number(draft.positionMessiness))));
    if (Number.isFinite(Number(draft.strokeMessiness))) state.strokeMessiness = Math.min(100, Math.max(0, Math.round(Number(draft.strokeMessiness))));
    if (Number.isFinite(Number(draft.correctionRate))) state.correctionRate = Math.min(100, Math.max(0, Math.round(Number(draft.correctionRate))));
    if (Number.isFinite(Number(draft.typoRate))) state.typoRate = Math.min(100, Math.max(0, Math.round(Number(draft.typoRate))));
    if (Number.isFinite(Number(draft.wordSpacing))) state.wordSpacing = Math.min(24, Math.max(2, Math.round(Number(draft.wordSpacing))));
    if (Number(draft.dpi) === 600) state.dpi = 600;
    else if (Number(draft.dpi) === 300) state.dpi = 300;
    if (Number.isFinite(Number(draft.fontSize))) el.fontSizeRange.value = Math.min(110, Math.max(68, Number(draft.fontSize)));
    if (Number.isFinite(Number(draft.lineSpacing))) el.lineSpacingRange.value = Math.min(154, Math.max(96, Number(draft.lineSpacing)));
    if (typeof draft.indent === "boolean") el.indentChk.checked = draft.indent;
    if (typeof draft.showPageNumbers === "boolean") el.pageNumberChk.checked = draft.showPageNumbers;
  }

  function syncFromControls() {
    // Re-render dynamic selection states after applying a saved draft.
    $$("button", el.lengthSeg).forEach((b) => b.classList.toggle("active", b.dataset.length === state.length));
    selectFont(state.selectedFont, false);
    selectPaper(state.selectedPaper, false);
    selectPresentation(state.selectedPresentation, false);
    setInk(state.inkHex, currentInkName(), false);
    el.fontSizeVal.textContent = el.fontSizeRange.value;
    if (state.selectedPaper !== "grid") el.lineSpacingVal.textContent = el.lineSpacingRange.value;
    syncAdvancedUI();
    updateCharCount();
  }

  function setBusy(busy) {
    state.busy = busy;
    [el.aiWriteBtn, el.polishBtn, el.expandBtn, el.renderBtn, el.downloadZipBtn, el.downloadPdfBtn].forEach((btn) => {
      if (btn) btn.classList.toggle("disabled", busy);
      if (btn && "disabled" in btn) btn.disabled = busy;
    });
    el.aiWriteBtn.classList.toggle("disabled", busy);
  }

  const LOADING_COPY = {
    write: {
      title: "AI 正在写稿",
      text: "正在理解题目与要求…",
      notes: [
        "正在理解题目与要求…",
        "正在安排段落和细节…",
        "正在把句子写顺…",
        "快写好了，正在收尾…",
      ],
      tail: "本地模型首次使用需要先载入内存，请稍微多等几秒。",
    },
    polish: {
      title: "AI 正在润色",
      text: "正在阅读原文…",
      notes: ["正在阅读原文…", "正在调整词句和节奏…", "正在核对语气…"],
      tail: "保留原意，只让表达更自然。",
    },
    expand: {
      title: "AI 正在扩写",
      text: "正在梳理原文…",
      notes: ["正在梳理原文…", "正在补充细节…", "正在让段落更饱满…"],
      tail: "扩写后会替换左侧正文，可继续手动修改。",
    },
    render: {
      title: "正在生成手写稿",
      text: "正在铺好真实纸纹…",
      notes: ["正在铺好真实纸纹…", "正在逐字誊写…", "正在调墨、晕染与光影…", "正在拍摄桌面实拍并装订 PDF…"],
      tail: "A4 · 300 DPI 高清渲染 + 桌面实拍，页数较多时需要多等几秒。",
    },
    extract: {
      title: "正在识别文档",
      text: "正在读取文件…",
      notes: ["正在读取文件…", "正在提取段落与表格…", "图片 / 扫描页正在本机 OCR…", "正在整理识别结果…"],
      tail: "Word / PDF 文字层秒开；图片和扫描 PDF 需要本机 OCR，通常几秒到十几秒，文件不会上传。",
    },
  };

  function showLoading(kind) {
    const copy = { ...(LOADING_COPY[kind] || LOADING_COPY.write) };
    if (kind === "render") {
      copy.tail = state.dpi === 600
        ? "600 DPI 高清输出（4960×7016）+ 逐字变体、墨迹与桌面实拍，页数较多时需要更久。"
        : "A4 · 300 DPI 高清渲染 + 桌面实拍，页数较多时需要多等几秒。";
    }
    el.loadingTitle.textContent = copy.title;
    el.loadingText.textContent = copy.text;
    el.loadingNote.textContent = copy.tail || "";
    el.loadingOverlay.hidden = false;
    let index = 0;
    let seconds = 0;
    const baseNotes = copy.notes.slice();
    const tick = () => {
      index = (index + 1) % baseNotes.length;
      el.loadingText.textContent = baseNotes[index];
    };
    const noteTick = () => {
      seconds += 1;
      if (seconds >= 7) {
        if (copy.tail) el.loadingNote.textContent = copy.tail;
        window.clearInterval(noteTimer);
      }
    };
    window.clearInterval(state.loadingTimer);
    state.loadingTimer = window.setInterval(tick, 2800);
    const noteTimer = window.setInterval(noteTick, 1000);
    state.noteTimer = noteTimer;
  }

  function hideLoading() {
    window.clearInterval(state.loadingTimer);
    window.clearInterval(state.noteTimer);
    state.loadingTimer = null;
    state.noteTimer = null;
    el.loadingOverlay.hidden = true;
  }

  async function runAI(mode) {
    if (state.busy) return;
    const prompt = el.promptInput.value.trim();
    const text = el.textInput.value.trim();
    if (mode === "write" && !prompt) {
      toast("先写下题目或写作要求，再让 AI 动笔。", "error");
      el.promptInput.focus();
      return;
    }
    if ((mode === "polish" || mode === "expand") && !text) {
      toast("正文还是空的，先让 AI 写一篇或粘贴一段文字。", "error");
      el.textInput.focus();
      return;
    }

    const payload = {
      mode,
      prompt,
      text: mode === "write" ? "" : text,
      length: state.length,
      tone: el.toneSelect.value,
    };

    setBusy(true);
    showLoading(mode);
    try {
      const data = await request("/api/ai", { method: "POST", body: payload });
      if (mode === "write") {
        let aiTitle = data.title || "";
        if (!aiTitle) {
          const match = prompt.match(/《([^《》]{1,30})》/);
          if (match) aiTitle = match[1].trim();
        }
        if (aiTitle && (!el.titleInput.value.trim() || el.titleInput.value.trim() === state.lastAutoTitle)) {
          el.titleInput.value = aiTitle;
          state.lastAutoTitle = aiTitle;
        }
        el.textInput.value = data.text;
      } else {
        el.textInput.value = data.text;
      }
      updateCharCount();
      saveDraft();
      const label = data.engine === "local" ? "本地 Qwen2.5-1.5B" : (data.engine_label || "外部 AI");
      setHint(`${label} 已完成 · 本次用时 ${data.elapsed} 秒${data.engine === "local" ? " · 0 调用费" : ""}`);
      toast(mode === "write" ? `正文写好了，共 ${data.char_count} 字，可继续修改。` : `${mode === "polish" ? "润色" : "扩写"}完成，共 ${data.char_count} 字。`, "success");
      flash(el.textInput);
      if (window.innerWidth <= 980) {
        $("#editorCard").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch (err) {
      setHint(err.message, "error");
      toast(err.message, "error");
    } finally {
      hideLoading();
      setBusy(false);
    }
  }

  function flash(node) {
    node.classList.add("flash");
    window.setTimeout(() => node.classList.remove("flash"), 700);
  }

  function pagesPayload(meta) {
    const pages = meta.pages || [];
    const id = encodeURIComponent(meta.id);
    const pdfHref = `/outputs/${id}/${encodeURIComponent(meta.pdf_name || "手写稿.pdf")}`;
    const baseName = `${meta.download_stem || "手写稿"}`;
    return { pages, pdfHref, baseName };
  }

  function showResult(meta, opts = {}) {
    state.current = meta;
    el.previewEmpty.hidden = true;
    el.previewContent.hidden = false;
    el.previewActions.hidden = false;
    const mode = meta.presentation === "photo" ? "photo" : "scan";
    const presentationName = meta.presentation_name || (mode === "photo" ? "桌面实拍" : "扫描纸面");
    const { pages, pdfHref, baseName } = pagesPayload(meta);
    const dpi = Number(meta.dpi) === 600 ? 600 : 300;
    el.previewSub.textContent = `${meta.page_count} 页 · ${meta.char_count} 字 · ${dpi} DPI · ${presentationName} · ${meta.font_name || ""} · ${meta.paper_name || ""}`;
    el.downloadPdfBtn.href = pdfHref;
    el.downloadPdfBtn.setAttribute("download", `${baseName}.pdf`);
    el.downloadPdfBtn.title = `PDF 是 A4 平面版（${dpi} DPI），可直接打印`;
    el.downloadZipBtn.onclick = () => {
      window.location.href = `/api/zip/${encodeURIComponent(meta.id)}`;
    };
    el.resultBar.innerHTML = `
      <div class="result-title">
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="8.5" stroke="currentColor" stroke-width="1.8"/><path d="m8.4 12.2 2.4 2.4 4.8-5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>
        ${esc(meta.title || "未命名手写稿")} · 已生成
      </div>
      <div class="result-facts">
        <span>共 <b>${esc(meta.page_count)}</b> 页</span>
        <span><b>${esc(meta.char_count)}</b> 字</span>
        <span>${esc(dpi)} DPI</span>
        <span>${esc(presentationName)}</span>
        <span>${esc(meta.font_name || "")} · ${esc(meta.paper_name || "")}</span>
        ${meta.correction_rate ? `<span>涂改 ${esc(meta.correction_rate)}%</span>` : ""}
        ${meta.typo_count ? `<span>错字 ${esc(meta.typo_count)} 处</span>` : ""}
        <span>用时 <b>${esc(meta.elapsed)}</b> 秒</span>
      </div>`;
    el.pagesContainer.innerHTML = pages.map((page, index) => {
      const isPhoto = mode === "photo";
      const previewSrc = isPhoto && page.photo_preview ? page.photo_preview : page.preview;
      const mainSrc = isPhoto && page.photo ? page.photo : page.png;
      const mainLabel = isPhoto ? "保存实拍图" : "保存本页 PNG";
      const mainExt = isPhoto ? "jpg" : "png";
      const mainSuffix = isPhoto ? "实拍" : "手写稿";
      const flatLink = isPhoto && page.png
        ? `<a href="${esc(page.png)}" download="${esc(baseName)}_第${esc(page.page)}页_平面.png">平面 PNG</a>`
        : "";
      return `
      <article class="page-card${isPhoto ? " photo" : ""}" style="animation-delay:${index * 70}ms">
        <a class="page-zoom" href="${esc(mainSrc)}" target="_blank" rel="noopener" title="点击查看原图">
          <img src="${esc(previewSrc)}" alt="第 ${esc(page.page)} 页手写稿预览" loading="lazy">
        </a>
        <div class="page-tools">
          <span class="page-label">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6 4.5h8l4 4v11H6z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M14 4.5v4h4" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>
            第 <span>${esc(page.page)}</span> 页 / 共 ${esc(meta.page_count)} 页
          </span>
          <span class="page-links">
            <a href="${esc(mainSrc)}" download="${esc(baseName)}_第${esc(page.page)}页_${mainSuffix}.${mainExt}">
              <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 4v10m0 0 3.4-3.4M12 14l-3.4-3.4M5 17v1.5A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5V17" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>
              ${mainLabel}
            </a>
            ${flatLink}
            <a href="${esc(mainSrc)}" target="_blank" rel="noopener">查看原图</a>
          </span>
        </div>
      </article>`;
    }).join("");
    if (opts.scroll !== false) el.previewStage.scrollTop = 0;
  }

  function resetPreview() {
    state.current = null;
    el.previewContent.hidden = true;
    el.previewActions.hidden = true;
    el.previewEmpty.hidden = false;
    el.previewSub.textContent = "生成后在这里预览，并可导出 PDF 与高清图片";
  }

  async function renderNow() {
    if (state.busy) return;
    if (!el.textInput.value.trim()) {
      toast("正文还是空的，请先输入或让 AI 生成文稿。", "error");
      el.textInput.focus();
      return;
    }
    const payload = {
      text: el.textInput.value,
      title: el.titleInput.value.trim(),
      signature: el.signatureInput.value.trim(),
      font_id: state.selectedFont,
      paper_id: state.selectedPaper,
      presentation: state.selectedPresentation,
      ink_hex: state.inkHex,
      neatness: state.neatness,
      font_size: Number(el.fontSizeRange.value),
      line_spacing: Number(el.lineSpacingRange.value),
      position_messiness: state.positionMessiness,
      stroke_messiness: state.strokeMessiness,
      correction_rate: state.correctionRate,
      typo_rate: state.typoRate,
      word_spacing: state.wordSpacing,
      dpi: state.dpi,
      show_page_numbers: el.pageNumberChk.checked,
      indent: el.indentChk.checked,
    };
    setBusy(true);
    showLoading("render");
    try {
      const meta = await request("/api/render", { method: "POST", body: payload });
      showResult(meta);
      if (window.innerWidth <= 980) {
        $(".preview-panel").scrollIntoView({ behavior: "smooth", block: "start" });
      }
      toast(`手写稿生成好了：共 ${meta.page_count} 页，用时 ${meta.elapsed} 秒。`, "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      hideLoading();
      setBusy(false);
    }
  }

  /* ---------- Document import ---------- */
  function setDocStatus(message, ok = false) {
    el.docStatus.textContent = message;
    el.docStatus.classList.toggle("ok", Boolean(ok));
  }

  async function uploadDocument(file) {
    if (!file || state.busy) return;
    setBusy(true);
    showLoading("extract");
    try {
      const form = new FormData();
      form.append("file", file);
      const data = await request("/api/extract", { method: "POST", body: form });
      const text = data.text || "";
      el.textInput.value = text;
      const suggested = (data.title || "").trim();
      if (suggested && (!el.titleInput.value.trim() || el.titleInput.value.trim() === state.lastAutoTitle)) {
        el.titleInput.value = suggested.slice(0, 40);
        state.lastAutoTitle = el.titleInput.value;
      }
      updateCharCount();
      saveDraft();
      const meta = data.meta || {};
      const bits = [];
      if (meta.chars) bits.push(`${meta.chars} 字`);
      if (meta.pages) bits.push(`${meta.pages} 页`);
      if (meta.ocr_pages) bits.push(`OCR ${meta.ocr_pages} 页`);
      if (meta.parser) bits.push(meta.parser);
      setDocStatus(`已识别：${data.filename || file.name} · ${bits.join(" · ")}`, true);
      const warningText = (meta.warnings || []).join("；");
      toast(`识别完成，已填入正文（${meta.chars || text.replace(/\s/g, "").length} 字）。${warningText ? warningText : ""}`, "success");
      flash(el.textInput);
      if (window.innerWidth <= 980) {
        $("#editorCard").scrollIntoView({ behavior: "smooth", block: "start" });
      }
    } catch (err) {
      setDocStatus(err.message, false);
      toast(err.message, "error");
    } finally {
      el.docFileInput.value = "";
      hideLoading();
      setBusy(false);
    }
  }

  /* ---------- User assets: font & paper ---------- */
  async function uploadFontFile(file) {
    if (!file) return null;
    if (!/\.(ttf|otf)$/i.test(file.name)) {
      toast("请选择 .ttf 或 .otf 字体文件。", "error");
      return null;
    }
    const form = new FormData();
    form.append("file", file);
    try {
      const data = await request("/api/upload_font", { method: "POST", body: form });
      replaceFonts(data.fonts || [...state.fonts, data.font]);
      selectFont(data.font.id);
      renderWorkshopFonts();
      toast(`字体「${data.font.name}」已加入，可以直接使用。`, "success");
      return data.font;
    } catch (err) {
      toast(err.message, "error");
      return null;
    }
  }

  async function uploadPaperFile(file) {
    if (!file) return;
    const stem = file.name.replace(/\.[^.]+$/, "").slice(0, 24) || "自定义纸张";
    const form = new FormData();
    form.append("file", file);
    form.append("name", stem);
    try {
      const data = await request("/api/upload_paper", { method: "POST", body: form });
      state.papers = data.papers || [...state.papers, data.paper];
      state.selectedPaper = data.paper.id;
      renderPapers();
      selectPaper(data.paper.id);
      toast(`纸张「${data.paper.name}」已加入。`, "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      el.paperFileInput.value = "";
    }
  }

  /* ---------- Personal font workshop ---------- */
  const workshop = { cells: [], drawing: null };

  function workshopBaseFonts() {
    return state.fonts.filter((font) => font.kind !== "personal");
  }

  function renderWorkshopFonts() {
    const baseFonts = workshopBaseFonts();
    const previous = el.personalBaseFont.value;
    el.personalBaseFont.innerHTML = baseFonts.map((font) =>
      `<option value="${esc(font.id)}">${esc(font.name)}</option>`
    ).join("");
    if (baseFonts.some((font) => font.id === previous)) {
      el.personalBaseFont.value = previous;
    } else {
      const fallback = baseFonts.find((font) => font.id === "yozai") || baseFonts[0];
      if (fallback) el.personalBaseFont.value = fallback.id;
    }

    const mine = state.fonts.filter((font) => font.kind === "custom" || font.kind === "personal");
    if (!mine.length) {
      el.myFontList.innerHTML = `<div class="my-font-empty">还没有自定义字体。写完保存后，会出现在这里。</div>`;
      return;
    }
    el.myFontList.innerHTML = mine.map((font) => {
      const sample = font.sample_url || `/static/font-samples/${encodeURIComponent(font.id)}.png`;
      return `<div class="my-font-item">
        <img src="${esc(sample)}" alt="">
        <span>${esc(font.name)}<small>${esc(font.desc)}</small></span>
        <button type="button" data-delete-font="${esc(font.id)}" title="删除这个字体" aria-label="删除字体">×</button>
      </div>`;
    }).join("");
  }

  async function deleteMyFont(fontId) {
    if (!window.confirm("删除这个自定义字体吗？已经生成的手写稿不受影响。")) return;
    try {
      const data = await request(`/api/delete_font/${encodeURIComponent(fontId)}`, { method: "POST", body: {} });
      replaceFonts(data.fonts || state.fonts.filter((font) => font.id !== fontId));
      renderWorkshopFonts();
      toast("已删除该字体。", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function glyphPoint(canvas, event) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: (event.clientX - rect.left) * canvas.width / Math.max(1, rect.width),
      y: (event.clientY - rect.top) * canvas.height / Math.max(1, rect.height),
    };
  }

  function updateGlyphProgress() {
    const count = workshop.cells.filter((cell) => cell.hasInk).length;
    const total = workshop.cells.length;
    el.glyphCount.textContent = count < 6 ? `已写 ${count} / ${total} · 至少 6 个` : `已写 ${count} / ${total}`;
    el.savePersonalFontBtn.disabled = count < 6;
    el.savePersonalFontBtn.classList.toggle("disabled", count < 6);
  }

  function clearGlyphCell(cell) {
    cell.ctx.clearRect(0, 0, cell.canvas.width, cell.canvas.height);
    cell.hasInk = false;
    cell.drawing = false;
    cell.last = null;
    cell.el.classList.remove("done", "active");
    updateGlyphProgress();
  }

  function buildWorkshop() {
    if (workshop.cells.length || !(state.workshopChars || []).length) return;
    el.glyphGrid.innerHTML = "";
    for (const ch of state.workshopChars) {
      const cellEl = document.createElement("div");
      cellEl.className = "glyph-cell";
      cellEl.dataset.char = ch;
      cellEl.innerHTML = `<span class="glyph-hint"></span><canvas width="160" height="160"></canvas><button class="glyph-clear" type="button" aria-label="清空这一格">×</button>`;
      cellEl.querySelector(".glyph-hint").textContent = ch;
      const canvas = cellEl.querySelector("canvas");
      const ctx = canvas.getContext("2d");
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.strokeStyle = "#1f2530";
      ctx.lineWidth = 10;
      const cell = { char: ch, el: cellEl, canvas, ctx, hasInk: false, drawing: false, last: null };
      const endStroke = () => {
        if (!cell.drawing) return;
        cell.drawing = false;
        cell.last = null;
        if (cell.hasInk) cell.el.classList.add("done");
        updateGlyphProgress();
      };
      canvas.addEventListener("pointerdown", (event) => {
        event.preventDefault();
        try { canvas.setPointerCapture(event.pointerId); } catch (err) { /* ignore */ }
        cell.drawing = true;
        cell.last = glyphPoint(canvas, event);
        cell.el.classList.add("active");
      });
      canvas.addEventListener("pointermove", (event) => {
        if (!cell.drawing) return;
        event.preventDefault();
        const point = glyphPoint(canvas, event);
        if (cell.last) {
          ctx.beginPath();
          ctx.moveTo(cell.last.x, cell.last.y);
          ctx.lineTo(point.x, point.y);
          ctx.stroke();
          cell.hasInk = true;
        }
        cell.last = point;
      });
      canvas.addEventListener("pointerup", endStroke);
      canvas.addEventListener("pointercancel", endStroke);
      canvas.addEventListener("pointerleave", (event) => { if (cell.drawing && event.buttons === 0) endStroke(); });
      cellEl.querySelector(".glyph-clear").addEventListener("click", (event) => {
        event.stopPropagation();
        clearGlyphCell(cell);
      });
      workshop.cells.push(cell);
      el.glyphGrid.appendChild(cellEl);
    }
    el.personalFontName.value = "我的手写体";
    updateGlyphProgress();
  }

  function openFontWorkshop() {
    buildWorkshop();
    renderWorkshopFonts();
    if (!el.fontDialog.open) el.fontDialog.showModal();
  }

  async function savePersonalFont() {
    const glyphs = {};
    for (const cell of workshop.cells) {
      if (cell.hasInk) glyphs[cell.char] = cell.canvas.toDataURL("image/png");
    }
    const count = Object.keys(glyphs).length;
    if (count < 6) {
      toast("至少写 6 个字再保存；建议写完 100 字，覆盖会更完整。", "error");
      return;
    }
    const name = el.personalFontName.value.trim() || "我的手写体";
    el.savePersonalFontBtn.disabled = true;
    el.savePersonalFontBtn.classList.add("disabled");
    try {
      const data = await request("/api/personal_font", {
        method: "POST",
        body: { name, base_font_id: el.personalBaseFont.value || "yozai", glyphs },
      });
      replaceFonts(data.fonts || [...state.fonts, data.font]);
      selectFont(data.font.id);
      el.fontDialog.close();
      toast(`「${data.font.name}」已生成，共 ${count} 个你的字形；没写的字会用基准字体补齐。`, "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      updateGlyphProgress();
    }
  }

  async function openFolder() {
    try {
      await request("/api/open_outputs", { method: "POST", body: {} });
    } catch (err) {
      toast(err.message, "error");
    }
  }

  /* ---------- History ---------- */
  async function refreshHistory() {
    el.historyList.innerHTML = `<div class="history-empty">正在读取最近作品…</div>`;
    try {
      const data = await request("/api/history");
      if (!data.items.length) {
        el.historyList.innerHTML = `<div class="history-empty">还没有生成过手写稿。<br>写好正文后点“生成手写稿”，作品会自动保存在这里。</div>`;
        return;
      }
      el.historyList.innerHTML = data.items.map((item) => `
        <div class="history-item" data-id="${esc(item.id)}">
          <img class="history-thumb" src="${esc(item.preview)}" alt="" loading="lazy">
          <button class="history-info" type="button" data-action="open">
            <strong>${esc(item.title || "未命名手写稿")}</strong>
            <small>${esc(item.created_at)} · ${esc(item.page_count)} 页 · ${esc(item.char_count)} 字 · ${esc(item.presentation_name || "扫描纸面")} · ${esc(item.font_name)} · ${esc(item.paper_name)}</small>
          </button>
          <button class="history-delete" type="button" data-action="delete" title="删除这份手写稿" aria-label="删除">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 7h14M10 7V5h4v2M7.5 7l.8 12h7.4l.8-12M10 10.5v5M14 10.5v5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
        </div>`).join("");
    } catch (err) {
      el.historyList.innerHTML = `<div class="history-empty">${esc(err.message)}</div>`;
    }
  }

  async function openHistory() {
    el.historyDialog.showModal();
    await refreshHistory();
  }

  async function handleHistoryClick(event) {
    const actionBtn = event.target.closest("[data-action]");
    if (!actionBtn) return;
    const item = actionBtn.closest(".history-item");
    if (!item) return;
    const id = item.dataset.id;
    if (actionBtn.dataset.action === "delete") {
      if (!window.confirm("确定删除这份手写稿吗？删除后不会恢复。")) return;
      try {
        await request(`/api/delete/${encodeURIComponent(id)}`, { method: "POST", body: {} });
        if (state.current && state.current.id === id) resetPreview();
        toast("已删除。", "success");
        await refreshHistory();
      } catch (err) {
        toast(err.message, "error");
      }
      return;
    }
    try {
      const data = await request(`/api/output/${encodeURIComponent(id)}`);
      showResult(data);
      el.historyDialog.close();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  /* ---------- Settings ---------- */
  function renderPresets() {
    el.presetRow.innerHTML = Object.entries(state.presets).map(([key, preset]) =>
      `<button type="button" class="preset-btn" data-preset="${esc(key)}" title="${esc(preset.note || "")}">${esc(preset.name)}</button>`
    ).join("");
    $$(".preset-btn", el.presetRow).forEach((btn) => {
      btn.addEventListener("click", () => applyPreset(btn.dataset.preset));
    });
  }

  function applyPreset(key) {
    const preset = state.presets[key];
    if (!preset) return;
    el.baseUrlInput.value = preset.base_url || "";
    el.modelInput.value = preset.model || "";
    el.apiKeyInput.value = "";
    el.apiKeyInput.placeholder = preset.key_hint || "API Key";
    el.presetNote.textContent = `${preset.note || ""} API Key 只保存在本机 data/settings.json。`;
    $$(".preset-btn", el.presetRow).forEach((b) => b.classList.toggle("active", b.dataset.preset === key));
    $$('input[name="engine"]', el.settingsForm).forEach((radio) => { radio.checked = radio.value === "external"; });
    syncEngineFields();
  }

  function syncEngineFields() {
    const engine = ($('input[name="engine"]:checked', el.settingsForm) || {}).value || "local";
    el.externalFields.classList.toggle("disabled", engine !== "external");
  }

  function openSettings() {
    const s = state.settings;
    $$('input[name="engine"]', el.settingsForm).forEach((radio) => { radio.checked = radio.value === s.engine; });
    el.baseUrlInput.value = s.base_url || "";
    el.modelInput.value = s.model || "";
    el.apiKeyInput.value = s.api_key || "";
    const matching = Object.entries(state.presets).find(([, p]) => p.base_url === s.base_url);
    $$(".preset-btn", el.presetRow).forEach((b) => b.classList.toggle("active", matching && b.dataset.preset === matching[0]));
    if (matching) {
      el.presetNote.textContent = `${matching[1].note || ""} API Key 只保存在本机 data/settings.json。`;
    } else {
      el.presetNote.textContent = "API Key 只保存在本机 data/settings.json，不会上传到其他地方。";
    }
    const info = (state.status && state.status.local_ai) || {};
    if (!info.available) {
      el.localModelState.textContent = "本地模型文件缺失（models / tools），可改用外部接口。";
    } else if (info.loaded) {
      el.localModelState.textContent = "本地 Qwen2.5-1.5B 已就绪，不联网、无调用费。";
    } else if (info.loading) {
      el.localModelState.textContent = "本地 Qwen2.5-1.5B 正在载入内存，稍等几秒即可。";
    } else {
      el.localModelState.textContent = "已随程序部署，不联网、无调用费；首次使用会先载入模型。";
    }
    syncEngineFields();
    el.settingsDialog.showModal();
  }

  async function saveSettings() {
    const engine = ($('input[name="engine"]:checked', el.settingsForm) || {}).value || "local";
    const baseUrl = el.baseUrlInput.value.trim();
    const model = el.modelInput.value.trim();
    const apiKey = el.apiKeyInput.value.trim();
    if (engine === "external") {
      if (!baseUrl) { toast("请填写 API 地址。", "error"); return; }
      if (!model) { toast("请填写模型名称。", "error"); return; }
      const localEndpoint = /(127\.0\.0\.1|localhost|0\.0\.0\.0)/.test(baseUrl);
      if (!apiKey && !localEndpoint) { toast("请填写 API Key，或切换回免费本地模型。", "error"); return; }
    }
    try {
      const data = await request("/api/settings", {
        method: "POST",
        body: { engine, base_url: baseUrl, model, api_key: apiKey },
      });
      state.settings = data.settings;
      refreshEngineUI();
      el.settingsDialog.close();
      toast("AI 引擎设置已保存。", "success");
      refreshStatusQuietly();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function refreshStatusQuietly() {
    try {
      const data = await request("/api/status");
      state.status = data;
      state.settings = data.settings;
      refreshEngineUI();
    } catch (err) { /* keep previous state */ }
  }

  /* ---------- Dialogs & misc ---------- */
  function wireBackdropClose(dialog) {
    dialog.addEventListener("click", (event) => {
      const rect = dialog.getBoundingClientRect();
      const inside = event.clientX >= rect.left && event.clientX <= rect.right && event.clientY >= rect.top && event.clientY <= rect.bottom;
      if (!inside) dialog.close();
    });
  }

  async function quitApp() {
    if (!window.confirm("确定要退出 AI 手写工坊吗？\n已生成的作品仍保存在 outputs 文件夹。")) return;
    try { await fetch("/api/shutdown", { method: "POST" }); } catch (err) { /* ignore */ }
    try { window.close(); } catch (err) { /* ignore */ }
    document.body.innerHTML = `<div style="min-height:100vh;display:grid;place-items:center;background:#f3eee4;font-family:'Microsoft YaHei',sans-serif;color:#3f4950;text-align:center;padding:24px;"><div><div style="font-family:SimSun,serif;font-size:26px;margin-bottom:10px;color:#202a32;">AI 手写工坊已退出</div><p style="margin:0;color:#8a8172;font-size:14px;">现在可以关闭这个窗口了。下次双击桌面上的 AI 手写工坊.exe 即可继续使用。</p></div></div>`;
  }

  function bindEvents() {
    el.aiCollapseBtn.addEventListener("click", () => {
      const collapsed = el.aiCardBody.classList.toggle("collapsed");
      el.aiCollapseBtn.setAttribute("aria-expanded", String(!collapsed));
    });

    el.promptInput.addEventListener("input", () => {
      $$(".chip", el.genreChips).forEach((b) => b.classList.toggle("active", b.dataset.prompt === el.promptInput.value));
      saveDraft();
    });
    el.titleInput.addEventListener("input", saveDraft);
    el.textInput.addEventListener("input", () => { updateCharCount(); saveDraft(); });
    el.signatureInput.addEventListener("input", saveDraft);
    el.toneSelect.addEventListener("change", saveDraft);
    el.fontSizeRange.addEventListener("input", () => { el.fontSizeVal.textContent = el.fontSizeRange.value; saveDraft(); });
    el.lineSpacingRange.addEventListener("input", () => {
      if (state.selectedPaper !== "grid") el.lineSpacingVal.textContent = el.lineSpacingRange.value;
      saveDraft();
    });
    el.indentChk.addEventListener("change", saveDraft);
    el.pageNumberChk.addEventListener("change", saveDraft);
    $$("button", el.neatSeg).forEach((btn) => btn.addEventListener("click", () => selectNeatness(btn.dataset.neat)));

    el.positionRange.addEventListener("input", () => {
      state.positionMessiness = Number(el.positionRange.value);
      updateMessinessUI();
      saveDraft();
    });
    el.strokeRange.addEventListener("input", () => {
      state.strokeMessiness = Number(el.strokeRange.value);
      updateMessinessUI();
      saveDraft();
    });
    el.correctionRange.addEventListener("input", () => {
      state.correctionRate = Number(el.correctionRange.value);
      el.correctionVal.textContent = `${state.correctionRate}%`;
      saveDraft();
    });
    el.typoRange.addEventListener("input", () => {
      state.typoRate = Number(el.typoRange.value);
      el.typoVal.textContent = `${state.typoRate}%`;
      saveDraft();
    });
    el.wordSpacingRange.addEventListener("input", () => {
      state.wordSpacing = Number(el.wordSpacingRange.value);
      el.wordSpacingVal.textContent = String(state.wordSpacing);
      saveDraft();
    });
    $$("button", el.dpiSeg).forEach((btn) => btn.addEventListener("click", () => {
      state.dpi = Number(btn.dataset.dpi) === 600 ? 600 : 300;
      syncAdvancedUI();
      saveDraft();
    }));

    // Document upload / drag & drop.
    el.uploadDocBtn.addEventListener("click", () => el.docFileInput.click());
    el.docFileInput.addEventListener("change", () => uploadDocument(el.docFileInput.files[0]));
    ["dragenter", "dragover"].forEach((name) => el.docDropZone.addEventListener(name, (event) => {
      event.preventDefault();
      el.docDropZone.classList.add("drag");
    }));
    ["dragleave", "drop"].forEach((name) => el.docDropZone.addEventListener(name, (event) => {
      event.preventDefault();
      el.docDropZone.classList.remove("drag");
    }));
    el.docDropZone.addEventListener("drop", (event) => {
      const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
      if (file) uploadDocument(file);
    });

    // Custom font / paper upload.
    el.uploadFontBtn.addEventListener("click", () => el.fontFileInput.click());
    el.fontFileInput.addEventListener("change", async () => {
      await uploadFontFile(el.fontFileInput.files[0]);
      el.fontFileInput.value = "";
    });
    el.uploadPaperBtn.addEventListener("click", () => el.paperFileInput.click());
    el.paperFileInput.addEventListener("change", () => uploadPaperFile(el.paperFileInput.files[0]));

    // Font workshop.
    el.fontWorkshopBtn.addEventListener("click", openFontWorkshop);
    el.openFontWorkshopBtn.addEventListener("click", openFontWorkshop);
    el.fontDialogCloseBtn.addEventListener("click", () => el.fontDialog.close());
    el.fontCancelBtn.addEventListener("click", () => el.fontDialog.close());
    el.savePersonalFontBtn.addEventListener("click", savePersonalFont);
    el.workshopImportBtn.addEventListener("click", () => el.workshopFontInput.click());
    el.workshopFontInput.addEventListener("change", async () => {
      await uploadFontFile(el.workshopFontInput.files[0]);
      el.workshopFontInput.value = "";
      renderWorkshopFonts();
    });
    el.glyphClearBtn.addEventListener("click", () => {
      if (!workshop.cells.some((cell) => cell.hasInk)) return;
      if (!window.confirm("清空所有已经写的字？")) return;
      workshop.cells.forEach(clearGlyphCell);
    });
    el.myFontList.addEventListener("click", (event) => {
      const btn = event.target.closest("[data-delete-font]");
      if (btn) deleteMyFont(btn.dataset.deleteFont);
    });

    el.aiWriteBtn.addEventListener("click", () => runAI("write"));
    el.polishBtn.addEventListener("click", () => runAI("polish"));
    el.expandBtn.addEventListener("click", () => runAI("expand"));
    el.renderBtn.addEventListener("click", renderNow);
    el.openFolderBtn.addEventListener("click", openFolder);

    el.settingsBtn.addEventListener("click", openSettings);
    $$('input[name="engine"]', el.settingsForm).forEach((radio) => radio.addEventListener("change", syncEngineFields));
    el.saveSettingsBtn.addEventListener("click", saveSettings);

    el.historyBtn.addEventListener("click", openHistory);
    el.historyList.addEventListener("click", handleHistoryClick);
    el.historyCloseBtn.addEventListener("click", () => el.historyDialog.close());

    el.helpBtn.addEventListener("click", () => el.helpDialog.showModal());
    el.helpCloseBtn.addEventListener("click", () => el.helpDialog.close());
    el.helpOkBtn.addEventListener("click", () => el.helpDialog.close());

    el.quitBtn.addEventListener("click", quitApp);

    el.settingsDialog.addEventListener("close", () => { /* no-op */ });
    [el.settingsDialog, el.historyDialog, el.helpDialog, el.fontDialog].forEach(wireBackdropClose);

    document.addEventListener("keydown", (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !document.querySelector("dialog[open]")) {
        event.preventDefault();
        renderNow();
      }
    });

    el.sampleImage.addEventListener("error", () => {
      el.sampleImage.style.display = "none";
    });
  }

  async function init() {
    bindEvents();
    try {
      const data = await request("/api/status");
      state.status = data;
      state.settings = data.settings || state.settings;
      state.fonts = data.fonts || [];
      state.papers = data.papers || [];
      state.presentations = data.presentations || [];
      state.inks = data.inks || [];
      state.lengths = data.lengths || [];
      state.tones = data.tones || [];
      state.chips = data.chips || [];
      state.presets = data.presets || {};
      state.workshopChars = data.font_workshop_chars || [];
      state.papers = data.papers || [];

      renderChips();
      renderLengths();
      renderTones();
      renderFonts();
      renderPapers();
      renderPresentations();
      renderInks();
      renderPresets();
      applyDraft(loadDraft());
      syncFromControls();
      refreshEngineUI();
      updateCharCount();
      buildWorkshop();
    } catch (err) {
      setHint(err.message, "error");
      toast(err.message, "error");
    }

    // Poll while the local model is warming so the hint updates by itself.
    window.setInterval(() => {
      if (state.busy || !state.status || state.settings.engine !== "local") return;
      const info = state.status.local_ai || {};
      if (info.available && !info.loaded) refreshStatusQuietly();
    }, 3500);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
