"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Shield, Lock, Mail, ArrowRight, AlertCircle, Sparkles } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      await login(email, password);
      router.push("/");
    } catch (err: any) {
      setError(err.message || "Authentication failed. Check your credentials.");
    } finally {
      setLoading(false);
    }
  };

  const handleDemoPreset = (demoEmail: string, demoPass: string) => {
    setEmail(demoEmail);
    setPassword(demoPass);
    setError(null);
  };

  return (
    <div className="min-h-screen flex flex-col justify-center items-center px-4 py-12 bg-[#fbfbfd]">
      <div className="w-full max-w-md space-y-6">
        {/* Brand header */}
        <div className="text-center space-y-2">
          <div className="inline-flex w-12 h-12 rounded-2xl bg-gradient-to-tr from-blue-600 to-indigo-500 items-center justify-center text-white shadow-md mb-1">
            <Shield className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-gray-900">
            TraceLine
          </h1>
          <p className="text-xs text-gray-500 max-w-xs mx-auto">
            Digital Evidence Timeline Generator & NLP Forensics Support Platform
          </p>
        </div>

        {/* Card */}
        <div className="p-8 rounded-3xl bg-white border border-gray-200/80 shadow-card space-y-6">
          {error && (
            <div className="p-3 rounded-2xl bg-red-50 border border-red-200 flex items-start space-x-2 text-xs text-red-600 animate-in fade-in">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-700">Email Address</label>
              <div className="relative">
                <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="investigator@traceline.demo"
                  className="w-full pl-10 pr-4 py-2.5 text-xs rounded-xl bg-gray-50 border border-gray-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-semibold text-gray-700">Password</label>
              <div className="relative">
                <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full pl-10 pr-4 py-2.5 text-xs rounded-xl bg-gray-50 border border-gray-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors shadow-sm disabled:opacity-50 flex items-center justify-center space-x-1.5 pt-2"
            >
              <span>{loading ? "Authenticating..." : "Sign In to Workspace"}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </form>

          {/* Quick Demo Credentials Picker */}
          <div className="pt-4 border-t border-gray-100 space-y-2.5">
            <div className="flex items-center space-x-1 text-[11px] font-semibold text-gray-400 uppercase tracking-wider">
              <Sparkles className="w-3.5 h-3.5 text-amber-500" />
              <span>Viva & Presentation Demo Accounts</span>
            </div>

            <div className="grid grid-cols-2 gap-2 text-left">
              <button
                type="button"
                onClick={() => handleDemoPreset("investigator@traceline.demo", "Invest@12345")}
                className="p-2.5 rounded-xl border border-blue-100 bg-blue-50/50 hover:bg-blue-100/50 transition-colors text-left"
              >
                <p className="text-[11px] font-semibold text-blue-800">Investigator</p>
                <p className="text-[10px] text-blue-600/70 truncate">investigator@traceline.demo</p>
              </button>

              <button
                type="button"
                onClick={() => handleDemoPreset("reviewer@traceline.demo", "Review@12345")}
                className="p-2.5 rounded-xl border border-amber-100 bg-amber-50/50 hover:bg-amber-100/50 transition-colors text-left"
              >
                <p className="text-[11px] font-semibold text-amber-800">Reviewer</p>
                <p className="text-[10px] text-amber-600/70 truncate">reviewer@traceline.demo</p>
              </button>

              <button
                type="button"
                onClick={() => handleDemoPreset("admin@traceline.demo", "Admin@12345")}
                className="p-2.5 rounded-xl border border-purple-100 bg-purple-50/50 hover:bg-purple-100/50 transition-colors text-left"
              >
                <p className="text-[11px] font-semibold text-purple-800">Administrator</p>
                <p className="text-[10px] text-purple-600/70 truncate">admin@traceline.demo</p>
              </button>

              <button
                type="button"
                onClick={() => handleDemoPreset("viewer@traceline.demo", "Viewer@12345")}
                className="p-2.5 rounded-xl border border-gray-200 bg-gray-50 hover:bg-gray-100 transition-colors text-left"
              >
                <p className="text-[11px] font-semibold text-gray-800">Viewer</p>
                <p className="text-[10px] text-gray-500 truncate">viewer@traceline.demo</p>
              </button>
            </div>
          </div>
        </div>

        {/* Prototype Disclaimer */}
        <p className="text-center text-[11px] text-gray-400 max-w-sm mx-auto leading-relaxed">
          TraceLine is an academic college research prototype. Authentication is backed by Argon2id hashing and server-side sessions with SHA-256 tokens.
        </p>
      </div>
    </div>
  );
}
