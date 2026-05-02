#!/bin/bash
# Quickstart: Aspirin + Colorectal Cancer Prevention Meta-Analysis
set -e

echo "=== Meta-Analysis Agent — Quickstart ==="
echo ""

# Step 0: Install
pip install -e "."

# Step 1: Generate default config or use example
echo "Step 1: Initializing config..."
meta-agent init --output my_meta_config.yaml --force

# Edit the config with your search terms, or use the example:
# cp examples/config_example.yaml my_meta_config.yaml

# Step 2: Search PubMed
echo ""
echo "Step 2: Searching PubMed..."
meta-agent search \
  "aspirin AND (colorectal cancer OR colorectal adenoma) AND prevention AND randomized" \
  --db pubmed \
  --max 100 \
  --output search_results.json

# Step 3: Screen results
echo ""
echo "Step 3: Screening results..."
meta-agent screen \
  --config examples/config_example.yaml \
  --search-file search_results.json \
  --output screening_results.json

# Step 4: Extract data
echo ""
echo "Step 4: Extracting data..."
meta-agent extract \
  --config examples/config_example.yaml \
  --screen-file screening_results.json \
  --output extraction_results.json

# Step 5: Run meta-analysis
echo ""
echo "Step 5: Running meta-analysis..."
meta-agent analyze \
  --config examples/config_example.yaml \
  --extract-file extraction_results.json \
  --model random \
  --output meta_results.json \
  --output-dir output/

# Step 6: Generate PRISMA
echo ""
echo "Step 6: Generating PRISMA diagram..."
meta-agent prisma --data meta_results.json --output output/prisma.svg

echo ""
echo "=== Done! Results in output/ ==="
ls -la output/
