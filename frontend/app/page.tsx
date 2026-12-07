import type { Metadata } from "next";
import Link from "next/link";

import { IntroHeader } from "@/components/intro/IntroHeader";
import { IntroSection } from "@/components/intro/IntroSection";
import { CadArmScene } from "@/components/visual/scenes/CadArmScene";
import { DraftingScene } from "@/components/visual/scenes/DraftingScene";
import { GearScene } from "@/components/visual/scenes/GearScene";
import { InspectionScene } from "@/components/visual/scenes/InspectionScene";

export const metadata: Metadata = {
  title: "AI Engineering Design Assistant",
  description:
    "Upload a CAD model and get a structured design review: geometry, manufacturability and cost. Capstone prototype.",
};

const SHEETS = [
  {
    sheet: "02",
    title: "Drafting",
    caption: "Every part starts as lines on a sheet.",
    Scene: DraftingScene,
  },
  {
    sheet: "03",
    title: "Mechanism",
    caption: "Geometry is measured from the solid, not guessed.",
    Scene: GearScene,
  },
  {
    sheet: "04",
    title: "Inspection",
    caption: "Walls below the process minimum get flagged.",
    Scene: InspectionScene,
  },
] as const;

const STEPS = [
  {
    step: "01",
    title: "Upload",
    body: "STEP, IGES or STL. Validated on the server and saved to your account, never sent to an outside service.",
  },
  {
    step: "02",
    title: "Measure",
    body: "Open CASCADE extracts volume, surface area, wall thickness and feature counts from the actual solid.",
  },
  {
    step: "03",
    title: "Evaluate",
    body: "Design-for-manufacturing rules and cost models run against those measurements for your chosen process.",
  },
  {
    step: "04",
    title: "Explain",
    body: "The AI turns the findings into plain-language issues and suggested changes, with the numbers attached.",
  },
] as const;

const STATUS = [
  "Web platform & upload workflow",
  "Accounts with saved work",
  "OCCT geometry extraction",
  "AI design review agent",
  "Manufacturing cost estimation",
  "3D model viewer",
  "Issue highlighting in the viewer",
  "Engineering reports",
] as const;

/**
 * Landing page.
 *
 * A drafting-table sheet set: the hero is a CAD session drawing a robotic
 * arm, followed by three smaller sheets. The copy stays honest about this
 * being a prototype, because overstating it is the quickest way to lose an
 * engineer's trust.
 */
export default function LandingPage() {
  return (
    <div className="min-h-dvh">
      <IntroHeader />

      <IntroSection className="pb-16 pt-14 sm:pt-20">
        <div className="grid items-center gap-12 lg:grid-cols-[1fr_1.15fr]">
          <div>
            <p className="intro-item annot text-accent-text">Sheet 01 · Capstone project</p>

            <h1 className="intro-item display mt-4 max-w-[15ch] text-balance text-4xl leading-[1.06] text-primary sm:text-5xl">
              Reviewing a CAD model shouldn&apos;t take all afternoon.
            </h1>

            <p className="intro-item mt-5 max-w-xl text-base leading-relaxed text-secondary">
              Checking whether a part is cheap to make, easy to machine and
              strong enough usually means three tools, a spreadsheet and a lot
              of experience. This puts that review in one place: upload a model,
              and get the measurements, the manufacturing concerns and the cost
              picture together, saved to your account.
            </p>

            <div className="intro-item mt-7 flex flex-wrap items-center gap-3">
              <Link
                href="/login?mode=signup"
                className="inline-flex h-11 items-center gap-2 rounded-md bg-accent px-6 text-sm font-semibold text-on-accent transition-colors hover:bg-accent-hover"
              >
                Get started
                <span aria-hidden>&rarr;</span>
              </Link>
              <Link
                href="/login"
                className="inline-flex h-11 items-center rounded-md border border-line-strong px-6 text-sm text-secondary transition-colors hover:bg-hover hover:text-primary"
              >
                I have an account
              </Link>
            </div>

            <p className="intro-item mt-5 text-xs leading-relaxed text-muted">
              Prototype for preliminary design assistance &mdash; not certified
              engineering software, and not a replacement for professional review.
            </p>
          </div>

          <figure className="intro-item sheet-corners rounded-md border border-line bg-sunken/60">
            <CadArmScene />
            <figcaption className="annot flex flex-wrap justify-between gap-2 border-t border-line px-4 py-2.5 text-muted">
              <span>DWG 01 · Robotic arm · Motion study</span>
              <span>Scale 1:4</span>
            </figcaption>
          </figure>
        </div>
      </IntroSection>

      <IntroSection className="border-t border-line-subtle py-16">
        <p className="intro-item annot text-accent-text">The sheet set</p>
        <h2 className="intro-item display mt-2 text-2xl text-primary">
          From first line to manufacturing verdict
        </h2>

        <div className="mt-8 grid gap-5 md:grid-cols-3">
          {SHEETS.map(({ sheet, title, caption, Scene }) => (
            <figure
              key={sheet}
              className="intro-item sheet-corners rounded-md border border-line bg-sunken/60"
            >
              <Scene />
              <figcaption className="border-t border-line px-4 py-3">
                <span className="annot text-accent-text">
                  Sheet {sheet} · {title}
                </span>
                <p className="mt-1 text-xs leading-relaxed text-secondary">{caption}</p>
              </figcaption>
            </figure>
          ))}
        </div>
      </IntroSection>

      <IntroSection className="border-t border-line-subtle py-16">
        <p className="intro-item annot text-accent-text">Method</p>
        <h2 className="intro-item display mt-2 text-2xl text-primary">
          Measure first, interpret second
        </h2>
        <p className="intro-item mt-3 max-w-2xl text-sm leading-relaxed text-secondary">
          The order matters. Geometry is measured by a CAD kernel, not guessed at
          by a language model. The AI reads verified numbers and explains what
          they mean for your part &mdash; so a recommendation can always be traced
          back to a measurement.
        </p>

        <ol className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((item) => (
            <li
              key={item.step}
              className="intro-item sheet-corners rounded-md border border-line bg-panel p-5"
            >
              <span className="numeric text-[11px] text-accent-text">{item.step}</span>
              <h3 className="display mt-2 text-base text-primary">{item.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-secondary">{item.body}</p>
            </li>
          ))}
        </ol>
      </IntroSection>

      <IntroSection className="border-t border-line-subtle py-16">
        <div className="grid gap-10 lg:grid-cols-[1fr_1.1fr]">
          <div>
            <p className="intro-item annot text-accent-text">Revision status</p>
            <h2 className="intro-item display mt-2 text-2xl text-primary">
              Where this actually stands
            </h2>
            <p className="intro-item mt-3 text-sm leading-relaxed text-secondary">
              This is a capstone build, and it says so. Upload a STEP, IGES, STL
              or FreeCAD file and it is measured with Open CASCADE, checked
              against manufacturing limits for your chosen process, explained by
              an AI agent, and priced with a cost model that shows its
              arithmetic.
            </p>
            <p className="intro-item mt-3 text-sm leading-relaxed text-secondary">
              The drawings on this page are illustrations, not output. Run an
              analysis and you get real measurements; nothing is fabricated to
              fill the screen.
            </p>
          </div>

          <dl className="intro-item divide-y divide-[color:var(--border-subtle)] rounded-md border border-line bg-panel">
            {STATUS.map((label) => (
              <div key={label} className="flex items-center justify-between gap-4 px-4 py-3">
                <dt className="text-xs text-secondary">{label}</dt>
                <dd className="shrink-0 rounded-full bg-ok-soft px-2 py-0.5 text-[10px] font-medium text-ok">
                  Built
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </IntroSection>

      <footer className="border-t border-line-subtle py-8">
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center justify-between gap-3 px-5">
          <p className="annot text-muted">
            AI Engineering Design Assistant · Capstone prototype
          </p>
          <Link href="/login?mode=signup" className="text-xs font-medium text-accent-text hover:underline">
            Get started &rarr;
          </Link>
        </div>
      </footer>
    </div>
  );
}
