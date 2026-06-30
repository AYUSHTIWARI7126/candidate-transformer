"""
One-off script to generate docs/architecture.svg — a static pipeline
diagram embedded in the README. Not part of the pipeline itself.
"""

STAGES = [
    ("Recruiter CSV", "Resume PDF", "#0F6E56"),
    ("Parser", "Parser", "#0F6E56"),
    ("Normalizer", "Normalizer", "#0F6E56"),
]

SVG = """<svg width="720" height="900" viewBox="0 0 720 900" xmlns="http://www.w3.org/2000/svg">
  <style>
    .box { rx: 8; stroke-width: 1; }
    .teal-fill { fill: #E1F5EE; stroke: #0F6E56; }
    .purple-fill { fill: #EEEDFE; stroke: #534AB7; }
    .amber-fill { fill: #FAEEDA; stroke: #854F0B; }
    .gray-fill { fill: #F1EFE8; stroke: #444441; }
    .title { font: bold 13px sans-serif; }
    .subtitle { font: 11px sans-serif; fill: #5F5E5A; }
    .teal-text { fill: #0F6E56; }
    .purple-text { fill: #534AB7; }
    .amber-text { fill: #854F0B; }
    .gray-text { fill: #444441; }
    .arrow { stroke: #B4B2A9; stroke-width: 1.5; fill: none; marker-end: url(#arrowhead); }
  </style>
  <defs>
    <marker id="arrowhead" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto">
      <path d="M0,0 L8,4 L0,8 Z" fill="#B4B2A9"/>
    </marker>
  </defs>

  <rect width="720" height="900" fill="#FAFAF8"/>

  <!-- Inputs -->
  <rect class="box teal-fill" x="60" y="20" width="180" height="44"/>
  <text class="title teal-text" x="150" y="47" text-anchor="middle">Recruiter CSV</text>

  <rect class="box teal-fill" x="480" y="20" width="180" height="44"/>
  <text class="title teal-text" x="570" y="47" text-anchor="middle">Resume PDF</text>

  <line class="arrow" x1="150" y1="64" x2="150" y2="100"/>
  <line class="arrow" x1="570" y1="64" x2="570" y2="100"/>

  <!-- Parsers -->
  <rect class="box teal-fill" x="60" y="100" width="180" height="52"/>
  <text class="title teal-text" x="150" y="122" text-anchor="middle">CSV Parser</text>
  <text class="subtitle" x="150" y="140" text-anchor="middle">Never raises; missing/corrupt -&gt; success=False</text>

  <rect class="box teal-fill" x="480" y="100" width="180" height="52"/>
  <text class="title teal-text" x="570" y="122" text-anchor="middle">PDF Parser</text>
  <text class="subtitle" x="570" y="140" text-anchor="middle">pdfplumber + regex heuristics</text>

  <line class="arrow" x1="150" y1="152" x2="150" y2="188"/>
  <line class="arrow" x1="570" y1="152" x2="570" y2="188"/>

  <!-- Normalizers -->
  <rect class="box teal-fill" x="60" y="188" width="180" height="52"/>
  <text class="title teal-text" x="150" y="210" text-anchor="middle">Normalizer</text>
  <text class="subtitle" x="150" y="228" text-anchor="middle">Phone, email, date</text>

  <rect class="box teal-fill" x="480" y="188" width="180" height="52"/>
  <text class="title teal-text" x="570" y="210" text-anchor="middle">Normalizer</text>
  <text class="subtitle" x="570" y="228" text-anchor="middle">Skills, date, experience</text>

  <line class="arrow" x1="150" y1="240" x2="150" y2="270"/>
  <line class="arrow" x1="570" y1="240" x2="570" y2="270"/>
  <line class="arrow" x1="150" y1="270" x2="310" y2="270"/>
  <line class="arrow" x1="570" y1="270" x2="410" y2="270"/>
  <line class="arrow" x1="360" y1="270" x2="360" y2="298"/>

  <!-- Canonical Mapper -->
  <rect class="box purple-fill" x="240" y="298" width="240" height="52"/>
  <text class="title purple-text" x="360" y="320" text-anchor="middle">Canonical Mapper</text>
  <text class="subtitle" x="360" y="338" text-anchor="middle">Source fields -&gt; canonical schema</text>

  <line class="arrow" x1="360" y1="350" x2="360" y2="382"/>

  <!-- Merge Engine -->
  <rect class="box purple-fill" x="240" y="382" width="240" height="52"/>
  <text class="title purple-text" x="360" y="404" text-anchor="middle">Merge Engine</text>
  <text class="subtitle" x="360" y="422" text-anchor="middle">Deterministic conflict resolution</text>

  <line class="arrow" x1="360" y1="434" x2="360" y2="466"/>

  <!-- Years Experience -->
  <rect class="box purple-fill" x="240" y="466" width="240" height="44"/>
  <text class="title purple-text" x="360" y="493" text-anchor="middle">Years-of-Experience Calculator</text>

  <line class="arrow" x1="360" y1="510" x2="360" y2="540"/>

  <!-- Confidence -->
  <rect class="box purple-fill" x="240" y="540" width="240" height="52"/>
  <text class="title purple-text" x="360" y="562" text-anchor="middle">Confidence Calculator</text>
  <text class="subtitle" x="360" y="580" text-anchor="middle">Per-field + overall score</text>

  <line class="arrow" x1="360" y1="592" x2="360" y2="624"/>

  <!-- Provenance -->
  <rect class="box purple-fill" x="240" y="624" width="240" height="52"/>
  <text class="title purple-text" x="360" y="646" text-anchor="middle">Provenance Builder</text>
  <text class="subtitle" x="360" y="664" text-anchor="middle">Source, method, transformation, confidence</text>

  <line class="arrow" x1="360" y1="676" x2="360" y2="708"/>

  <!-- Projection -->
  <rect class="box amber-fill" x="240" y="708" width="240" height="52"/>
  <text class="title amber-text" x="360" y="730" text-anchor="middle">Projection Engine</text>
  <text class="subtitle" x="360" y="748" text-anchor="middle">Runtime config reshapes output</text>

  <line class="arrow" x1="480" y1="734" x2="540" y2="734"/>
  <rect class="box amber-fill" x="540" y="712" width="130" height="44"/>
  <text class="title amber-text" x="605" y="738" text-anchor="middle" style="font-size:12px">Runtime Config</text>

  <line class="arrow" x1="360" y1="760" x2="360" y2="792"/>

  <!-- Validation -->
  <rect class="box gray-fill" x="240" y="792" width="240" height="44"/>
  <text class="title gray-text" x="360" y="819" text-anchor="middle">Validation</text>

  <line class="arrow" x1="360" y1="836" x2="360" y2="862"/>

  <!-- Output -->
  <rect class="box gray-fill" x="240" y="862" width="240" height="36"/>
  <text class="title gray-text" x="360" y="884" text-anchor="middle">Output JSON</text>
</svg>
"""

if __name__ == "__main__":
    with open("docs/architecture.svg", "w") as f:
        f.write(SVG)
    print("Architecture diagram written to docs/architecture.svg")
