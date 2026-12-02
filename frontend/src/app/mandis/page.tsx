import { MandiComparison } from "@/components/modules/MandiComparison";
import { NationwideMarketDirectory } from "@/components/modules/NationwideMarketDirectory";

export default function MandisPage() {
  return (
    <div className="space-y-8">
      <MandiComparison />
      <NationwideMarketDirectory />
    </div>
  );
}
