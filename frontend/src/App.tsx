import { TrafficCone } from "lucide-react";

export default function App() {
  return (
    <main className="grid min-h-screen place-content-center gap-3 bg-neutral-950 p-6 text-white">
      <TrafficCone size={36} className="text-orange-500" aria-hidden="true" />
      <h1 className="text-4xl font-semibold">TrafficMind</h1>
      <p className="text-neutral-300">M01 foundation</p>
    </main>
  );
}
