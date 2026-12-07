import { Badge } from "@/components/ui/Badge";
import { DataTable, Td } from "@/components/ui/DataTable";
import type { FormatInfo } from "@/types/api";

/**
 * Supported-format reference.
 *
 * Distinguishes "we accept this file" from "we can parse this file" so the
 * upload page never overstates the platform's current capability.
 */
export function FormatSupportTable({ formats }: { formats: FormatInfo[] }) {
  return (
    <DataTable columns={["Format", "Extensions", "Type", "Geometry parsing"]}>
      {formats.map((format) => (
        <tr key={format.key}>
          <Td className="font-medium text-primary">
            {format.label}
            <span className="mt-0.5 block max-w-md text-[11px] font-normal leading-relaxed text-muted">
              {format.note}
            </span>
          </Td>
          <Td numeric>{format.extensions.join(", ")}</Td>
          <Td>
            {format.kind === "boundary_representation" ? "Solid (B-Rep)" : "Mesh"}
          </Td>
          <Td>
            {format.parsing_implemented ? (
              <Badge tone="ok">Available</Badge>
            ) : (
              // Only reachable when the CAD kernel is missing on the server.
              <Badge tone="warn">Unavailable on this server</Badge>
            )}
          </Td>
        </tr>
      ))}
    </DataTable>
  );
}
