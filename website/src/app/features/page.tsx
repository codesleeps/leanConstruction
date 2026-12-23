import Link from "next/link";
import {
  ArrowRight,
  CheckCircle,
  Clock,
  BarChart3,
  Brain,
  Leaf,
  TrendingUp,
  Zap,
  FileText,
  Upload,
  ClipboardCheck,
  Calculator,
  ListChecks,
  AlertCircle,
} from "lucide-react";

const mainFeatures = [
  {
    id: "cost-model",
    name: "Cost Overrun Model",
    description:
      "Tracks original budget, current cost range and spend to date for the project, and models the gap across the eight lean waste categories.",
    icon: Brain,
    color: "bg-purple-500",
    bullets: [
      "Original budget, current cost range and spend to date side by side",
      "Eight lean waste categories: defects, waiting, transport, inventory, motion, over-processing, over-production, unused talent",
      "Waste allocation is an editorial model split, not an audited figure — and the app says so on the page",
    ],
  },
  {
    id: "programme",
    name: "Programme Timeline",
    description:
      "A dated record of milestones and reviews with status, so slippage shows up against the original schedule rather than being discovered late.",
    icon: Clock,
    color: "bg-blue-500",
    bullets: [
      "Milestones and reviews with dates and status",
      "Schedule variance against the original baseline",
      "Import a programme from CSV or Excel (.csv, .xlsx, .xlsm)",
    ],
  },
  {
    id: "tasks",
    name: "Task Register",
    description:
      "Open work with owner, priority, status and estimated versus actual hours, so effort can be compared with the plan.",
    icon: ListChecks,
    color: "bg-teal-500",
    bullets: [
      "Owner, priority, status, due date, estimated and actual hours",
      "Blocker reason captured on every open task (materials, design, labour, weather, prerequisite work)",
      "Edit a task inline or add one from the quick-add form",
    ],
  },
  {
    id: "last-planner",
    name: "Last Planner PPC",
    description:
      "Weekly commitments scored as Percent Plan Complete, with the reason recorded whenever a commitment is not met.",
    icon: ClipboardCheck,
    color: "bg-cyan-500",
    bullets: [
      "PPC per week: commitments met divided by commitments made",
      "This week's view alongside the weekly trend",
      "Reason codes for incomplete commitments, matching the blocker reasons on tasks",
    ],
  },
  {
    id: "waste-logs",
    name: "Waste Logs",
    description:
      "Site-level waste entries classified by lean waste type and rolled up into cost totals per category.",
    icon: Leaf,
    color: "bg-green-500",
    bullets: [
      "Each entry records date, location, waste type, quantity and cost",
      "Category totals roll up into the cost overrun model",
      "Quick-add form on the project page",
    ],
  },
  {
    id: "fuel",
    name: "Fuel Reconciliation",
    description:
      "Matches litres delivered to each bowser against what plant hours account for, and flags unexplained draw.",
    icon: TrendingUp,
    color: "bg-amber-500",
    bullets: [
      "Deliveries per bowser against logged usage",
      "Unreconciled draw flagged per bowser and per period",
      "CO2e and an indicative fuel cost at the rate you enter",
    ],
  },
  {
    id: "report",
    name: "Weekly Report Pack",
    description:
      "One pack per project: Last Planner PPC, open tasks with blocker reasons, waste log and fuel reconciliation — downloadable as PDF or Excel.",
    icon: FileText,
    color: "bg-rose-500",
    bullets: [
      "PDF for circulation, spreadsheet for the numbers",
      "Built from the same data as the dashboard, so figures match",
      "Open it from the dashboard header",
    ],
  },
  {
    id: "dashboard",
    name: "Project Dashboard",
    description:
      "One live view of budget, programme, tasks and waste across your projects.",
    icon: BarChart3,
    color: "bg-indigo-500",
    bullets: [
      "Budget, programme, task and waste status on one screen",
      "Switch between your projects from the project selector",
      "Links straight through to each working view",
    ],
  },
  {
    id: "assistant",
    name: "AI Project Assistant",
    description:
      "Ask questions in plain language and get answers grounded in the project's stored cost, programme and task data.",
    icon: Zap,
    color: "bg-orange-500",
    bullets: [
      "Answers drawn from your project's own records, not generic advice",
      "Understands PPC, the weekly report pack, quick-add entries and fuel CO2e and cost",
      "Ask in the panel on the dashboard",
    ],
  },
];

const alsoIncluded = [
  {
    name: "Programme import",
    description: "Upload a CSV or Excel programme (.csv, .xlsx, .xlsm) and have the tasks and dates populated for you.",
    icon: Upload,
  },
  {
    name: "CSV templates",
    description: "Ready-made templates for programme, fuel deliveries and fuel usage, so the import format is never a guess.",
    icon: FileText,
  },
  {
    name: "Blocker reason codes",
    description: "Every open task carries a reason code, which feeds the PPC view and the weekly report.",
    icon: AlertCircle,
  },
  {
    name: "Quick-add forms",
    description: "Add a task, a waste entry, a fuel delivery or a usage record without leaving the page.",
    icon: ListChecks,
  },
  {
    name: "Fuel cost and CO2e",
    description: "Enter your own diesel rate and the app converts litres to cost and to CO2e.",
    icon: Calculator,
  },
  {
    name: "Print-ready report pack",
    description: "PDF for the site meeting, Excel for the finance file — one click each from the dashboard.",
    icon: FileText,
  },
];

export default function FeaturesPage() {
  return (
    <div className="overflow-x-hidden">
      {/* Hero */}
      <section className="relative pt-32 pb-20 gradient-bg overflow-hidden">
        <div className="absolute inset-0 opacity-10">
          <div
            className="absolute inset-0"
            style={{
              backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.4'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
            }}
          />
        </div>

        <div className="container-custom relative z-10">
          <div className="text-center max-w-4xl mx-auto">
            <h1 className="text-4xl md:text-5xl lg:text-6xl font-heading font-bold text-white">
              Features that are{" "}
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-yellow-300 to-green-300">
                built and live
              </span>
            </h1>
            <p className="mt-6 text-lg md:text-xl text-white/80">
              Everything listed on this page is in the product today and can be
              tried on the live demo. Roadmap items are on their own section at
              the bottom, labelled as such.
            </p>
          </div>
        </div>

        <div className="absolute bottom-0 left-0 right-0">
          <svg viewBox="0 0 1440 120" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path
              d="M0 120L60 110C120 100 240 80 360 70C480 60 600 60 720 65C840 70 960 80 1080 85C1200 90 1320 90 1380 90L1440 90V120H1380C1320 120 1200 120 1080 120C960 120 840 120 720 120C600 120 480 120 360 120C240 120 120 120 60 120H0Z"
              fill="#F9FAFB"
            />
          </svg>
        </div>
      </section>

      {/* Main features */}
      <section className="section-padding bg-gray-50">
        <div className="container-custom">
          <div className="grid md:grid-cols-2 gap-8 max-w-7xl mx-auto">
            {mainFeatures.map((feature) => (
              <div
                key={feature.id}
                id={feature.id}
                className="bg-white rounded-2xl p-8 shadow-sm hover:shadow-md transition-shadow"
              >
                <div
                  className={`w-14 h-14 rounded-2xl ${feature.color} flex items-center justify-center mb-6`}
                >
                  <feature.icon className="w-7 h-7 text-white" />
                </div>
                <h2 className="text-2xl font-heading font-bold text-gray-900">
                  {feature.name}
                </h2>
                <p className="mt-3 text-gray-600">{feature.description}</p>
                <ul className="mt-6 space-y-3">
                  {feature.bullets.map((bullet) => (
                    <li key={bullet} className="flex items-start gap-3">
                      <CheckCircle className="w-5 h-5 text-green-500 flex-shrink-0 mt-0.5" />
                      <span className="text-sm text-gray-700">{bullet}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Also included */}
      <section className="section-padding bg-white">
        <div className="container-custom">
          <div className="text-center max-w-3xl mx-auto mb-16">
            <h2 className="text-3xl md:text-4xl font-heading font-bold text-gray-900">
              Also{" "}
              <span className="gradient-text">included</span>
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              The smaller pieces that make the working views usable day to day.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
            {alsoIncluded.map((feature) => (
              <div key={feature.name} className="flex gap-4 p-6 rounded-xl hover:bg-gray-50 transition-colors">
                <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center flex-shrink-0">
                  <feature.icon className="w-6 h-6 text-primary-600" />
                </div>
                <div>
                  <h3 className="font-heading font-semibold text-gray-900">{feature.name}</h3>
                  <p className="mt-1 text-sm text-gray-600">{feature.description}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Honest roadmap */}
      <section id="roadmap" className="section-padding bg-gray-50">
        <div className="container-custom max-w-4xl mx-auto">
          <div className="text-center max-w-3xl mx-auto mb-12">
            <h2 className="text-3xl md:text-4xl font-heading font-bold text-gray-900">
              Planned, <span className="gradient-text">not built yet</span>
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              We would rather you hear it from us than find out on the demo.
            </p>
          </div>

          <div className="space-y-6">
            <div className="bg-white rounded-2xl p-6 shadow-sm">
              <h3 className="font-heading font-semibold text-gray-900 text-lg">
                Integrations with other construction software
              </h3>
              <p className="mt-2 text-gray-600">
                Custom integrations are live as outbound webhooks: point a
                webhook at your own endpoint and we POST signed JSON when a
                report is generated or a waste log is added. Named connectors
                to Procore, Autodesk Construction Cloud, PlanGrid, QuickBooks
                and Microsoft Project are a planned path, not live today.
                Primavera P6, Sage and Bluebeam would need your own licence to
                connect.
              </p>
            </div>
            <div className="bg-white rounded-2xl p-6 shadow-sm">
              <h3 className="font-heading font-semibold text-gray-900 text-lg">
                Mobile apps
              </h3>
              <p className="mt-2 text-gray-600">
                Mobile access is an installable web app (PWA) — add it to your
                home screen, it runs standalone and keeps a cached shell when
                the signal drops. Quick-add forms and weekly tasks work on a
                phone. There is no App Store or Play Store app.
              </p>
            </div>
            <div className="bg-white rounded-2xl p-6 shadow-sm">
              <h3 className="font-heading font-semibold text-gray-900 text-lg">
                Multi-language support
              </h3>
              <p className="mt-2 text-gray-600">
                The interface is English only.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="section-padding bg-white">
        <div className="container-custom">
          <div className="relative overflow-hidden rounded-3xl gradient-bg p-12 md:p-20">
            <div className="absolute inset-0 opacity-10">
              <div
                className="absolute inset-0"
                style={{
                  backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.4'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
                }}
              />
            </div>

            <div className="relative z-10 text-center max-w-3xl mx-auto">
              <h2 className="text-3xl md:text-4xl lg:text-5xl font-heading font-bold text-white">
                See it on the live demo
              </h2>
              <p className="mt-6 text-lg md:text-xl text-white/80">
                Load the HS2 Phase 1 reference project and try every feature on
                this page against real published programme figures.
              </p>
              <div className="mt-10 flex flex-col sm:flex-row gap-4 justify-center">
                <Link
                  href="/signup"
                  className="btn-primary bg-white text-primary-700 hover:bg-gray-100 text-lg px-8 py-4"
                >
                  Start Free Trial
                  <ArrowRight className="ml-2 h-5 w-5" />
                </Link>
                <Link
                  href="/contact"
                  className="btn-secondary border-white/30 text-white hover:bg-white/10 text-lg px-8 py-4"
                >
                  Schedule a Demo
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
