import React, { useState, useEffect } from "react";

const ApiKeyPopup = ({ onApiKeySet }) => {
  const [apiKey, setApiKey] = useState("");
  const [dontShow, setDontShow] = useState(false);

  useEffect(() => {
    const savedKey = localStorage.getItem("userApiKey");
    const hidePopup = localStorage.getItem("hideApiKeyPopup");
    if (savedKey && hidePopup === "true") {
      onApiKeySet(savedKey);
    }
  }, [onApiKeySet]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (apiKey) {
      localStorage.setItem("userApiKey", apiKey);
      if (dontShow) {
        localStorage.setItem("hideApiKeyPopup", "true");
      }
      onApiKeySet(apiKey);
    }
  };

  return (
    <div style={{
      position: "fixed", top: 0, left: 0, width: "100%", height: "100%", background: "rgba(0,0,0,0.5)", zIndex: 9999,
      display: "flex", alignItems: "center", justifyContent: "center"
    }}>
      <form onSubmit={handleSubmit} style={{ background: "#fff", padding: 32, borderRadius: 8, minWidth: 320 }}>
        <h2>Enter API Key</h2>
        <input
          type="text"
          placeholder="Your API Key"
          value={apiKey}
          onChange={e => setApiKey(e.target.value)}
          required
          style={{ width: "100%", marginBottom: 12 }}
        />
        <div style={{ marginBottom: 12 }}>
          <label>
            <input
              type="checkbox"
              checked={dontShow}
              onChange={e => setDontShow(e.target.checked)}
            />
            {" Don't show again if key is set"}
          </label>
        </div>
        <button type="submit" style={{ width: "100%" }}>Save API Key</button>
      </form>
    </div>
  );
};

export default ApiKeyPopup;
