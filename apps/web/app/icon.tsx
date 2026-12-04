import { ImageResponse } from "next/og";

export const size = { width: 48, height: 48 };
export const contentType = "image/png";

export default function Icon() {
  return new ImageResponse(<div style={{
    width: "100%", height: "100%", display: "flex", justifyContent: "center", alignItems: "center",
    borderRadius: 11, background: "#b3eb57", color: "#17200b", fontSize: 31, fontWeight: 750,
  }}>C</div>,size);
}
