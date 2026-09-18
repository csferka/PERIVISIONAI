import { redirect } from "next/navigation";

// The alert inbox is the landing page (design §6).
export default function Home() {
  redirect("/alerts");
}
