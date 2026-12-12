import type { Metadata } from "next";
import { UploadScreen } from "@/components/upload/upload-screen";

export const metadata: Metadata = { title: "Încarcă o piesă" };

export default function Page() {
  return <UploadScreen />;
}
