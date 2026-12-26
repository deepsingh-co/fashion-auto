/* RePlace — API client.
   Every call goes to the local FastAPI server with the HttpOnly session cookie.
   Mutating requests attach the per-session X-CSRF-Token header. */
(function () {
  "use strict";
  window.RP = window.RP || {};

  class ApiError extends Error {
    constructor(status, message) {
      super(message || "Request failed.");
      this.name = "ApiError";
      this.status = status;
    }
  }

  let csrfToken = "";

  function setCsrf(token) {
    csrfToken = token || "";
  }

  async function request(method, path, body) {
    const headers = { Accept: "application/json" };
    const init = { method: method, credentials: "same-origin", headers: headers, cache: "no-store" };
    if (body !== undefined && body !== null) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    if (method !== "GET" && method !== "HEAD" && csrfToken) {
      headers["X-CSRF-Token"] = csrfToken;
    }
    let resp;
    try {
      resp = await fetch(path, init);
    } catch (err) {
      throw new ApiError(0, "Could not reach the local RePlace server. Make sure it is still running.");
    }
    let data = null;
    const text = await resp.text();
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (err) {
        data = null;
      }
    }
    if (!resp.ok) {
      let message = data && data.detail ? data.detail : "Request failed (" + resp.status + ").";
      if (Array.isArray(message)) {
        message = message.map(function (item) { return item.msg || ""; }).join("; ");
      }
      throw new ApiError(resp.status, String(message));
    }
    return data;
  }

  function get(path) { return request("GET", path); }
  function post(path, body) { return request("POST", path, body === undefined ? {} : body); }
  function put(path, body) { return request("PUT", path, body); }
  function del(path) { return request("DELETE", path); }

  const api = {
    ApiError: ApiError,
    setCsrf: setCsrf,
    request: request,
    get: get,
    post: post,
    put: put,
    del: del,

    health: function () { return get("/api/health"); },
    configStatus: function () { return get("/api/config/status"); },
    me: function () { return get("/api/me"); },
    logout: function () { return post("/api/auth/logout", {}); },

    saveGeminiKey: function (apiKey) { return post("/api/gemini/key", { api_key: apiKey }); },
    removeGeminiKey: function () { return del("/api/gemini/key"); },

    skills: function () { return get("/api/skills"); },
    createSkill: function (payload) { return post("/api/skills", payload); },
    uploadSkill: function (filename, content) { return post("/api/skills/upload", { filename: filename, content: content }); },
    importSkillGithub: function (repoUrl, slug) { return post("/api/skills/import-github", { repo_url: repoUrl, slug: slug || null }); },
    importSkillZip: async function (file, slug) {
      const headers = {
        Accept: "application/json",
        "Content-Type": file.type || "application/zip",
        "X-Filename": encodeURIComponent(file.name || "custom-skill.zip")
      };
      if (slug) { headers["X-Slug"] = encodeURIComponent(slug); }
      if (csrfToken) { headers["X-CSRF-Token"] = csrfToken; }
      let resp;
      try {
        resp = await fetch("/api/skills/import-zip", {
          method: "POST",
          credentials: "same-origin",
          headers: headers,
          body: file,
          cache: "no-store"
        });
      } catch (err) {
        throw new ApiError(0, "Could not reach the local RePlace server.");
      }
      let data = null;
      try { data = await resp.json(); } catch (err) { data = null; }
      if (!resp.ok) {
        throw new ApiError(resp.status, (data && data.detail) || "Could not import the .zip skill archive.");
      }
      return data;
    },
    customSkill: function (id) { return get("/api/skills/" + encodeURIComponent(id) + "/custom"); },
    updateSkill: function (id, payload) { return put("/api/skills/" + encodeURIComponent(id), payload); },
    deleteSkill: function (id) { return del("/api/skills/" + encodeURIComponent(id)); },

    studioOptions: function () { return get("/api/studio/options"); },
    studioPrompt: function (payload) { return post("/api/studio/prompt", payload); },
    studioGenerations: function () { return get("/api/studio/generations"); },
    studioGenerate: function (payload) { return post("/api/studio/generate", payload); },
    respeedGeneration: function (id, speedShift) { return post("/api/studio/generations/" + encodeURIComponent(id) + "/respeed", { speed_shift: speedShift }); },
    renderGeneration: function (id, alertMethod) { return post("/api/studio/generations/" + encodeURIComponent(id) + "/render", { alert_method: alertMethod || "in_app" }); },
    importGenerationFromFolder: function (id, folderPath, filename) {
      return post("/api/studio/generations/" + encodeURIComponent(id) + "/import-from-folder", { folder_path: folderPath, filename: filename });
    },
    mergeGenerationAudio: function (id) { return post("/api/studio/generations/" + encodeURIComponent(id) + "/merge-audio", {}); },
    scanOutputFolder: function (folderPath) { return post("/api/output-folder/scan", { folder_path: folderPath }); },
    uploadGenerationVideo: async function (id, file) {
      const headers = {
        Accept: "application/json",
        "Content-Type": file.type || "video/mp4",
        "X-Filename": encodeURIComponent(file.name || "gemini_video.mp4")
      };
      if (csrfToken) { headers["X-CSRF-Token"] = csrfToken; }
      let resp;
      try {
        resp = await fetch("/api/studio/generations/" + encodeURIComponent(id) + "/import-video", {
          method: "POST",
          credentials: "same-origin",
          headers: headers,
          body: file,
          cache: "no-store"
        });
      } catch (err) {
        throw new ApiError(0, "Could not reach the local RePlace server. Make sure it is still running.");
      }
      let data = null;
      try { data = await resp.json(); } catch (err) { data = null; }
      if (!resp.ok) {
        throw new ApiError(resp.status, (data && data.detail) || "Could not import the video file.");
      }
      return data;
    },

    projects: function () { return get("/api/projects"); },
    project: function (id) { return get("/api/projects/" + encodeURIComponent(id)); },
    createProject: function (payload) { return post("/api/projects", payload); },
    reviseProject: function (id, feedback) { return post("/api/projects/" + encodeURIComponent(id) + "/revise", { feedback: feedback }); },
    approveProject: function (id) { return post("/api/projects/" + encodeURIComponent(id) + "/approve", {}); },
    retryProject: function (id) { return post("/api/projects/" + encodeURIComponent(id) + "/retry", {}); },
    attachProjectAudio: function (id, version) { return post("/api/projects/" + encodeURIComponent(id) + "/attach-audio", { version: version || null }); },
    deleteProject: function (id) { return del("/api/projects/" + encodeURIComponent(id)); },

    connections: function () { return get("/api/connections"); },
    deleteConnection: function (id) { return del("/api/connections/" + encodeURIComponent(id)); },

    alerts: function () { return get("/api/settings/alerts"); },
    saveSmtp: function (payload) { return put("/api/settings/alerts/smtp", payload); },
    saveTelegram: function (payload) { return put("/api/settings/alerts/telegram", payload); },
    testAlert: function (channel) { return post("/api/settings/alerts/test", { channel: channel }); },

    schedules: function () { return get("/api/schedules"); },
    createSchedule: function (payload) { return post("/api/schedules", payload); },
    deleteSchedule: function (id) { return del("/api/schedules/" + encodeURIComponent(id)); },

    queue: function () { return get("/api/queue"); },
    retryJob: function (id) { return post("/api/queue/" + encodeURIComponent(id) + "/retry", {}); },

    notifications: function () { return get("/api/notifications"); },
    readNotifications: function () { return post("/api/notifications/read", {}); },

    tracker: function () { return get("/api/tracker/summary"); }
  };

  window.RP.api = api;
})();
