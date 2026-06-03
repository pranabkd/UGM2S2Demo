import React from "react";
import { ChatKit, useChatKit } from "@openai/chatkit-react";

function GovernedPolicyChat() {
  const { control } = useChatKit({
    api: {
      async getClientSecret(existing) {
        console.log("getClientSecret called. existing =", existing);

        const res = await fetch("http://localhost:8000/api/chatkit/session", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            user_id: "demo_user_001",
          }),
        });

        const data = await res.json();
        console.log("session response:", data);

        if (!res.ok) {
          throw new Error(data.detail || "Failed to create ChatKit session");
        }

        return data.client_secret;
      },
    },
  });

  return (
    <div style={{ height: "80vh", width: "100%" }}>
      <ChatKit control={control} />
    </div>
  );
}

export default GovernedPolicyChat;