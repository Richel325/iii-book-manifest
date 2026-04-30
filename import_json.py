import json
import argparse
import urllib.request
import urllib.error
import os
import re

def fetch_manifest(source):
    """Fetch a manifest from a URL or local file."""
    if source.startswith("http://") or source.startswith("https://"):
        try:
            with urllib.request.urlopen(source) as response:
                return json.loads(response.read().decode())
        except urllib.error.URLError as e:
            print(f"Error fetching URL {source}: {e}")
            return None
    else:
        try:
            with open(source, "r") as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Error: File not found: {source}")
            return None
        except json.JSONDecodeError as e:
            print(f"Error parsing JSON in {source}: {e}")
            return None

def extract_canvas(manifest, index):
    """Extract the canvas from a single canvas manifest."""
    if "items" not in manifest or len(manifest["items"]) == 0:
        print(f"Warning: No canvases found in manifest {index + 1}")
        return None

    canvas = manifest["items"][0]

    # Rename canvas IDs to avoid conflicts using page number
    page_num = f"p{index + 1}"
    old_canvas_id = canvas["id"]

    canvas["id"] = re.sub(r'/canvas/[^/]+$', f'/canvas/{page_num}', canvas["id"])

    # Update annotation page, annotation and target IDs
    if "items" in canvas:
        for ann_page in canvas["items"]:
            ann_page["id"] = re.sub(r'/page/[^/]+$', f'/page/{page_num}/1', ann_page["id"])
            if "items" in ann_page:
                for i, annotation in enumerate(ann_page["items"]):
                    ann_page_num = str(index + 1).zfill(4)
                    annotation["id"] = re.sub(
                        r'/annotation/[^/]+$',
                        f'/annotation/p{ann_page_num}-image',
                        annotation["id"]
                    )
                    # Update target to match new canvas ID
                    if annotation.get("target") == old_canvas_id:
                        annotation["target"] = canvas["id"]

    return canvas

def build_book_manifest(canvases, manifest_id, label, output_behavior="paged"):
    """Build a IIIF book manifest from a list of canvases."""
    return {
        "@context": "http://iiif.io/api/presentation/3/context.json",
        "id": manifest_id,
        "type": "Manifest",
        "label": {
            "en": [label]
        },
        "behavior": [output_behavior],
        "items": canvases
    }

def main():
    parser = argparse.ArgumentParser(
        description="Combine multiple single canvas IIIF manifests into a book manifest"
    )
    parser.add_argument(
        "manifests",
        nargs="+",
        help="Paths or URLs to single canvas manifest JSON files (in page order)"
    )
    parser.add_argument(
        "--id",
        required=True,
        help="The ID (URL) for the output book manifest"
    )
    parser.add_argument(
        "--label",
        default="Combined Book Manifest",
        help="Label for the book manifest (default: 'Combined Book Manifest')"
    )
    parser.add_argument(
        "--behavior",
        default="paged",
        choices=["paged", "individuals", "continuous"],
        help="Viewing behavior for the book manifest (default: paged)"
    )
    parser.add_argument(
        "--output",
        default="book-manifest.json",
        help="Output filename (default: book-manifest.json)"
    )

    args = parser.parse_args()

    print(f"\n📖 Building book manifest from {len(args.manifests)} canvas(es)...\n")

    canvases = []
    for index, source in enumerate(args.manifests):
        print(f"  Processing [{index + 1}/{len(args.manifests)}]: {source}")
        manifest = fetch_manifest(source)
        if manifest is None:
            print(f"  ⚠️  Skipping manifest {index + 1} due to errors\n")
            continue
        canvas = extract_canvas(manifest, index)
        if canvas:
            canvases.append(canvas)
            label = canvas.get("label", {}).get("en", ["Unknown"])[0]
            print(f"  ✅ Added canvas: \"{label}\"\n")

    if not canvases:
        print("❌ No valid canvases found. Exiting.")
        return

    book_manifest = build_book_manifest(
        canvases,
        manifest_id=args.id,
        label=args.label,
        output_behavior=args.behavior
    )

    with open(args.output, "w") as f:
        json.dump(book_manifest, f, indent=2)

    print(f"✅ Book manifest created successfully!")
    print(f"   Pages:    {len(canvases)}")
    print(f"   Behavior: {args.behavior}")
    print(f"   Output:   {args.output}\n")

if __name__ == "__main__":
    main()