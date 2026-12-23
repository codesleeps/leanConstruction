import Link from "next/link";
import Image from "next/image";
import {
  ArrowRight,
  CheckCircle,
  BarChart3,
  Brain,
  Camera,
  Shield,
  Zap,
  Users,
  TrendingUp,
  Clock,
  DollarSign,
  Leaf,
} from "lucide-react";

const features = [
  {
    name: "Cost Overrun Model",
    description: "Tracks original budget, current cost range and spend to date, and models the gap across the eight lean waste categories (an editorial allocation, not an audited figure).",
    icon: Brain,
    color: "bg-purple-500",
  },
  {
    name: "Programme Timeline",
    description: "A dated record of milestones and reviews with status, so slippage is visible against the original schedule.",
    icon: Clock,
    color: "bg-blue-500",
  },
  {
    name: "Task Register",
    description: "Open tasks with owner, priority, status and estimated versus actual hours, so effort can be compared with plan.",
    icon: CheckCircle,
    color: "bg-teal-500",
  },
  {
    name: "Waste Logs",
    description: "Site-level waste entries classified by lean waste type, rolled up into cost totals per category.",
    icon: Leaf,
    color: "bg-green-500",
  },
  {
    name: "Fuel Reconciliation",
    description: "Matches litres delivered to each bowser against what plant hours account for, flags unexplained draw, and shows CO2e and an indicative fuel cost at the rate you enter.",
    icon: TrendingUp,
    color: "bg-amber-500",
  },
  {
    name: "Weekly Report Pack",
    description: "Last Planner PPC, open tasks with blocker reasons, waste log and fuel reconciliation in one pack you can download as PDF or Excel.",
    icon: CheckCircle,
    color: "bg-rose-500",
  },
  {
    name: "Project Dashboard",
    description: "One live view of budget, programme, tasks and waste, plus the health of every analysis module.",
    icon: BarChart3,
    color: "bg-indigo-500",
  },
  {
    name: "AI Project Assistant",
    description: "Ask questions in plain language and get answers grounded in the project's stored cost, programme and task data.",
    icon: Zap,
    color: "bg-orange-500",
  },
];

const stats = [
  { value: "£32.7bn", label: "2012 cost estimate", icon: DollarSign },
  { value: "£87.7–102.7bn", label: "Cost to complete (May 2026)", icon: TrendingUp },
  { value: "£47.7bn", label: "Spent to date (DfT, Dec 2026)", icon: Leaf },
  { value: "£500m", label: "Disallowable costs found (NAO)", icon: Clock },
];

const dataSources = [
  "NAO HS2 progress reports",
  "Stewart Review (June 2025)",
  "Lovegrove Review (May 2026)",
  "DfT statements",
];



export default function HomePage() {
  return (
    <>
      {/* Hero Section */}
      <section className="relative min-h-screen flex items-center gradient-bg overflow-hidden">
        {/* Background Pattern */}
        <div className="absolute inset-0 opacity-10">
          <div className="absolute inset-0" style={{
            backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.4'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
          }} />
        </div>

        {/* Floating Elements */}
        <div className="absolute top-20 left-10 w-72 h-72 bg-white/10 rounded-full blur-3xl animate-float" />
        <div className="absolute bottom-20 right-10 w-96 h-96 bg-secondary-500/20 rounded-full blur-3xl animate-float animate-delay-300" />

        <div className="container-custom relative z-10 pt-32 pb-20">
          <div className="grid lg:grid-cols-2 gap-12 items-center">
            <div className="text-center lg:text-left">
              <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-white/10 backdrop-blur-sm border border-white/20 text-white text-sm mb-6">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75"></span>
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500"></span>
                </span>
                Now with AI project assistant
              </div>

              <h1 className="text-4xl md:text-5xl lg:text-6xl font-heading font-bold text-white leading-tight">
                Build Smarter with{" "}
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-yellow-300 to-green-300">
                  AI-Powered
                </span>{" "}
                Construction
              </h1>

              <p className="mt-6 text-lg md:text-xl text-white/80 max-w-2xl">
                A lean construction analytics platform: cost overrun modelling, programme
                tracking, waste logging and an AI assistant that answers from your project data —
                built on the published HS2 London–Birmingham Phase 1 record.
              </p>

              <div className="mt-10 flex flex-col sm:flex-row gap-4 justify-center lg:justify-start">
                <Link href="/signup" className="btn-primary text-lg px-8 py-4">
                  Create free account
                  <ArrowRight className="ml-2 h-5 w-5" />
                </Link>
                <Link href="/features" className="btn-secondary text-lg px-8 py-4 bg-white/10 border-white/30 text-white hover:bg-white/20">
                  See How It Works
                </Link>
              </div>

              <div className="mt-8 text-center lg:text-left">
                <Link
                  href="/login"
                  className="text-sm font-semibold text-white hover:text-primary-200 transition-colors"
                >
                  Already have an account? Sign In →
                </Link>
              </div>

              <div className="mt-10 flex items-center gap-3 justify-center lg:justify-start text-white/80 text-sm">
                <CheckCircle className="h-5 w-5 text-green-400" />
                <span>Dashboard, task register and AI assistant included on the free account</span>
              </div>
            </div>

            {/* Hero Image/Dashboard Preview */}
            <div className="relative">
              <div className="relative bg-white/10 backdrop-blur-lg rounded-2xl border border-white/20 p-4 shadow-2xl">
                <div className="aspect-video bg-gradient-to-br from-gray-900 to-gray-800 rounded-xl overflow-hidden">
                  <div className="p-4 space-y-4">
                    {/* Mock Dashboard Header */}
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <div className="w-3 h-3 rounded-full bg-red-500" />
                        <div className="w-3 h-3 rounded-full bg-yellow-500" />
                        <div className="w-3 h-3 rounded-full bg-green-500" />
                      </div>
                      <div className="text-white/60 text-xs">Lean AI Construction Dashboard</div>
                    </div>
                    {/* Project snapshot */}
                    <div className="grid grid-cols-3 gap-3">
                      <div className="bg-white/5 rounded-lg p-3">
                        <div className="text-green-400 text-xs mb-1">Original estimate</div>
                        <div className="text-white text-lg font-bold">£32.7bn</div>
                        <div className="mt-2 text-white/50 text-[10px]">DfT, 2012</div>
                      </div>
                      <div className="bg-white/5 rounded-lg p-3">
                        <div className="text-blue-400 text-xs mb-1">Spent to date</div>
                        <div className="text-white text-lg font-bold">£47.7bn</div>
                        <div className="mt-2 text-white/50 text-[10px]">DfT, Dec 2026</div>
                      </div>
                      <div className="bg-white/5 rounded-lg p-3">
                        <div className="text-purple-400 text-xs mb-1">Current estimate</div>
                        <div className="text-white text-lg font-bold">£87.7bn+</div>
                        <div className="mt-2 text-white/50 text-[10px]">Upper case £102.7bn</div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
              {/* Floating Badge */}
              <div className="absolute -bottom-4 -left-4 bg-white rounded-xl shadow-xl p-4 flex items-center gap-3">
                <div className="w-12 h-12 rounded-full bg-green-100 flex items-center justify-center">
                  <CheckCircle className="w-6 h-6 text-green-600" />
                </div>
                <div>
                  <div className="text-sm font-semibold text-gray-900">Project data loaded</div>
                  <div className="text-xs text-gray-500">Budget, programme, tasks and waste</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Wave Divider */}
        <div className="absolute bottom-0 left-0 right-0">
          <svg viewBox="0 0 1440 120" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M0 120L60 110C120 100 240 80 360 70C480 60 600 60 720 65C840 70 960 80 1080 85C1200 90 1320 90 1380 90L1440 90V120H1380C1320 120 1200 120 1080 120C960 120 840 120 720 120C600 120 480 120 360 120C240 120 120 120 60 120H0Z" fill="#F9FAFB" />
          </svg>
        </div>
      </section>

      {/* Evidence Base Section */}
      <section className="py-12 bg-gray-50">
        <div className="container-custom">
          <p className="text-center text-sm font-medium text-gray-500 mb-6">
            BUILT ON THE PUBLISHED HS2 LONDON–BIRMINGHAM PHASE 1 RECORD
          </p>
          <div className="flex flex-wrap justify-center gap-3">
            {dataSources.map((source) => (
              <span
                key={source}
                className="px-4 py-2 rounded-full bg-white border border-gray-200 text-sm text-gray-700"
              >
                {source}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Stats Section */}
      <section className="py-20 bg-white">
        <div className="container-custom">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-8">
            {stats.map((stat) => (
              <div key={stat.label} className="text-center">
                <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-primary-100 mb-4">
                  <stat.icon className="w-8 h-8 text-primary-600" />
                </div>
                <div className="text-4xl md:text-5xl font-heading font-bold text-gray-900">
                  {stat.value}
                </div>
                <div className="mt-2 text-gray-600">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="section-padding bg-gray-50">
        <div className="container-custom">
          <div className="text-center max-w-3xl mx-auto mb-16">
            <h2 className="text-3xl md:text-4xl font-heading font-bold text-gray-900">
              Everything you need to build{" "}
              <span className="gradient-text">smarter</span>
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              Our comprehensive platform combines AI technology with lean construction
              principles to help you deliver projects on time and under budget.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 justify-items-center">
            {features.map((feature) => (
              <div key={feature.name} className="card card-hover w-full max-w-sm">
                <div className={`w-12 h-12 rounded-xl ${feature.color} flex items-center justify-center mb-4`}>
                  <feature.icon className="w-6 h-6 text-white" />
                </div>
                <h3 className="text-xl font-heading font-semibold text-gray-900 mb-2">
                  {feature.name}
                </h3>
                <p className="text-gray-600">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-12 text-center">
            <Link href="/features" className="btn-primary">
              Explore All Features
              <ArrowRight className="ml-2 h-5 w-5" />
            </Link>
          </div>
        </div>
      </section>

      {/* Method Section */}
      <section className="py-20 bg-white overflow-hidden">
        <div className="container-custom">
          <div className="text-center max-w-3xl mx-auto mb-16">
            <h2 className="text-3xl md:text-4xl font-heading font-bold text-gray-900">
              Every figure is{" "}
              <span className="gradient-text">traceable</span>
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              Cost, schedule and waste values are stored per project. The assistant answers from
              those records and names the numbers it used, so nothing is invented.
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            {[
              {
                title: "Eight lean waste categories",
                body: "Entries are classified as defects, overproduction, waiting, non-utilised talent, transportation, inventory, motion or excess processing, with cost rolled up per category.",
              },
              {
                title: "Budget, spent, estimate",
                body: "Original budget, spend to date and a current cost range are held separately, so overrun is shown as a band against the original baseline rather than a single opinion.",
              },
              {
                title: "Source-noted assistant",
                body: "The AI assistant is grounded in the project's stored overrun, timeline, task and waste records, and is instructed to say when the data does not answer the question.",
              },
            ].map((item) => (
              <div key={item.title} className="card">
                <h3 className="text-lg font-heading font-semibold text-gray-900 mb-2">{item.title}</h3>
                <p className="text-gray-600 text-sm">{item.body}</p>
              </div>
            ))}
          </div>

          <div className="text-center mt-12">
            <p className="text-sm text-gray-500">
              The current dataset is HS2 London–Birmingham Phase 1, compiled from published NAO,
              DfT and review-body figures. The waste-category split is a modelled editorial
              allocation, not an audited figure. Additional projects are stored in the same structure.
            </p>
          </div>
        </div>
      </section>

      {/* How It Works Section */}
      < section className="section-padding bg-white" >
        <div className="container-custom">
          <div className="text-center max-w-3xl mx-auto mb-16">
            <h2 className="text-3xl md:text-4xl font-heading font-bold text-gray-900">
              Get started in{" "}
              <span className="gradient-text">minutes</span>
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              Our platform is designed to be intuitive and easy to use.
              Here's how you can transform your construction projects.
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            {[
              {
                step: "01",
                title: "Connect Your Data",
                description: "Import your existing project data or start fresh. Our platform integrates with popular tools like Procore, Autodesk, and more.",
              },
              {
                step: "02",
                title: "AI Analyzes Everything",
                description: "Our AI engine processes your data to identify waste, predict delays, and find optimization opportunities automatically.",
              },
              {
                step: "03",
                title: "Take Action & Save",
                description: "Receive actionable insights and recommendations. Implement changes and watch your efficiency and savings grow.",
              },
            ].map((item) => (
              <div key={item.step} className="relative">
                <div className="text-6xl font-heading font-bold text-primary-100 mb-4">
                  {item.step}
                </div>
                <h3 className="text-xl font-heading font-semibold text-gray-900 mb-2">
                  {item.title}
                </h3>
                <p className="text-gray-600">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section >

      {/* CTA Section */}
      < section className="section-padding bg-white" >
        <div className="container-custom">
          <div className="relative overflow-hidden rounded-3xl gradient-bg p-12 md:p-20">
            {/* Background Pattern */}
            <div className="absolute inset-0 opacity-10">
              <div className="absolute inset-0" style={{
                backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.4'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
              }} />
            </div>

            <div className="relative z-10 text-center max-w-3xl mx-auto">
              <h2 className="text-3xl md:text-4xl lg:text-5xl font-heading font-bold text-white">
                Ready to transform your construction projects?
              </h2>
              <p className="mt-6 text-lg md:text-xl text-white/80">
                Join 500+ construction teams already using Lean AI Construction to build smarter,
                faster, and more sustainably.
              </p>
              <div className="mt-10 flex flex-col sm:flex-row gap-4 justify-center">
                <Link href="/signup" className="btn-primary bg-white text-primary-700 hover:bg-gray-100 text-lg px-8 py-4">
                  Start Your Free Trial
                  <ArrowRight className="ml-2 h-5 w-5" />
                </Link>
                <Link href="/book-demo" className="btn-secondary border-white/30 text-white hover:bg-white/10 text-lg px-8 py-4">
                  Book a Demo
                </Link>
              </div>
              <p className="mt-6 text-sm text-white/60">
                No credit card required • 14-day free trial • Cancel anytime
              </p>
            </div>
          </div>
        </div>
      </section >
    </>
  );
}