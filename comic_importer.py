"""
Comic Importer — Utility to prepare comic images for the video pipeline.

Supports:
1. CBZ/CBR comic archives → extracted page images
2. PDF comics → page images
3. Image folders → organized & renamed
4. Individual images → copied into project structure

Creates a clean project directory structure ready for comic_director.py.
"""
import os
import sys
import shutil
import zipfile
import subprocess
from pathlib import Path
from PIL import Image


SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}
SUPPORTED_ARCHIVE_EXTS = {".cbz", ".zip", ".cbr", ".rar"}
SUPPORTED_PDF_EXTS = {".pdf"}


def extract_cbz(archive_path: Path, output_dir: Path) -> list[Path]:
    """Extract images from a CBZ/ZIP comic archive."""
    print(f"📦 Extracting CBZ/ZIP archive: {archive_path.name}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    extracted = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in sorted(zf.namelist()):
            ext = Path(info).suffix.lower()
            if ext in SUPPORTED_IMAGE_EXTS:
                # Extract to output dir with flat name
                data = zf.read(info)
                out_name = f"page_{len(extracted)+1:03d}{ext}"
                out_path = output_dir / out_name
                out_path.write_bytes(data)
                extracted.append(out_path)
                
    print(f"   ✅ Extracted {len(extracted)} pages")
    return extracted


def extract_cbr(archive_path: Path, output_dir: Path) -> list[Path]:
    """Extract images from a CBR/RAR archive. Requires unrar on PATH."""
    print(f"📦 Extracting CBR/RAR archive: {archive_path.name}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Try unrar
    try:
        result = subprocess.run(
            ["unrar", "e", "-o+", str(archive_path), str(output_dir)],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError(f"unrar failed: {result.stderr}")
    except FileNotFoundError:
        # Try 7z as fallback
        try:
            result = subprocess.run(
                ["7z", "e", str(archive_path), f"-o{output_dir}", "-y"],
                capture_output=True, text=True
            )
            if result.returncode != 0:
                raise RuntimeError(f"7z failed: {result.stderr}")
        except FileNotFoundError:
            raise RuntimeError(
                "Cannot extract CBR: install 'unrar' or '7z' and add to PATH.\n"
                "  Windows: choco install unrar  OR  choco install 7zip\n"
                "  Linux:   sudo apt install unrar"
            )
    
    # Collect and rename extracted images
    extracted = []
    for f in sorted(output_dir.iterdir()):
        if f.suffix.lower() in SUPPORTED_IMAGE_EXTS:
            new_name = f"page_{len(extracted)+1:03d}{f.suffix.lower()}"
            new_path = output_dir / new_name
            if f != new_path:
                f.rename(new_path)
            extracted.append(new_path)
    
    print(f"   ✅ Extracted {len(extracted)} pages")
    return extracted


def extract_pdf(pdf_path: Path, output_dir: Path, dpi: int = 200) -> list[Path]:
    """Convert PDF pages to images. Uses pdf2image (poppler) or PyMuPDF."""
    print(f"📄 Converting PDF to images: {pdf_path.name}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    extracted = []
    
    # Try PyMuPDF first (most reliable)
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(pdf_path)
        for i, page in enumerate(doc):
            zoom = dpi / 72.0
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            out_path = output_dir / f"page_{i+1:03d}.jpg"
            pix.save(str(out_path))
            extracted.append(out_path)
        doc.close()
        print(f"   ✅ Converted {len(extracted)} pages (via PyMuPDF)")
        return extracted
    except ImportError:
        pass
    
    # Fallback: pdf2image
    try:
        from pdf2image import convert_from_path
        images = convert_from_path(pdf_path, dpi=dpi)
        for i, img in enumerate(images):
            out_path = output_dir / f"page_{i+1:03d}.jpg"
            img.save(str(out_path), "JPEG", quality=95)
            extracted.append(out_path)
        print(f"   ✅ Converted {len(extracted)} pages (via pdf2image)")
        return extracted
    except ImportError:
        pass
    
    raise RuntimeError(
        "Cannot convert PDF: install PyMuPDF or pdf2image.\n"
        "  pip install PyMuPDF   (recommended)\n"
        "  pip install pdf2image  (requires poppler)"
    )


def import_images(source_dir: Path, output_dir: Path) -> list[Path]:
    """Copy and organize images from a directory."""
    print(f"🖼️ Importing images from: {source_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Collect all images (including subdirs)
    all_images = sorted([
        f for f in source_dir.rglob("*")
        if f.suffix.lower() in SUPPORTED_IMAGE_EXTS and f.is_file()
    ])
    
    if not all_images:
        raise FileNotFoundError(f"No images found in {source_dir}")
    
    extracted = []
    for i, img_path in enumerate(all_images):
        ext = img_path.suffix.lower()
        if ext == ".bmp" or ext == ".tiff":
            # Convert to JPEG for efficiency
            ext = ".jpg"
        out_path = output_dir / f"page_{i+1:03d}{ext}"
        
        if ext != img_path.suffix.lower():
            # Need to convert
            img = Image.open(img_path).convert("RGB")
            img.save(str(out_path), quality=95)
        else:
            shutil.copy2(img_path, out_path)
        
        extracted.append(out_path)
    
    print(f"   ✅ Imported {len(extracted)} pages")
    return extracted


def validate_pages(pages: list[Path]) -> list[dict]:
    """Validate and report on imported pages."""
    print(f"\n📊 Validating {len(pages)} pages:")
    info = []
    for p in pages:
        img = Image.open(p)
        w, h = img.size
        ratio = w / h
        orientation = "landscape" if ratio > 1.2 else ("portrait" if ratio < 0.8 else "square")
        size_kb = p.stat().st_size / 1024
        info.append({
            "path": p,
            "width": w,
            "height": h,
            "ratio": ratio,
            "orientation": orientation,
            "size_kb": size_kb,
        })
        print(f"   {p.name}: {w}×{h} ({orientation}, {size_kb:.0f}KB)")
    
    return info


def setup_project(
    source: str | Path,
    project_name: str,
    base_dir: Path = None,
) -> Path:
    """
    Import a comic from any source into a project directory.
    
    Args:
        source: Path to CBZ/CBR/PDF file, or directory of images
        project_name: Name for the project
        base_dir: Base directory (default: current dir)
    
    Returns:
        Path to the panels directory ready for comic_director.py
    """
    source = Path(source)
    if base_dir is None:
        base_dir = Path(".")
    
    # Create project structure
    panels_dir = base_dir / "comic_projects" / project_name / "panels"
    panels_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\n{'='*60}")
    print(f"📚 COMIC IMPORTER: Setting up [{project_name}]")
    print(f"{'='*60}")
    
    if source.is_file():
        ext = source.suffix.lower()
        if ext in {".cbz", ".zip"}:
            pages = extract_cbz(source, panels_dir)
        elif ext in {".cbr", ".rar"}:
            pages = extract_cbr(source, panels_dir)
        elif ext in {".pdf"}:
            pages = extract_pdf(source, panels_dir)
        elif ext in SUPPORTED_IMAGE_EXTS:
            # Single image — just copy it
            shutil.copy2(source, panels_dir / f"page_001{ext}")
            pages = [panels_dir / f"page_001{ext}"]
        else:
            raise ValueError(f"Unsupported file type: {ext}")
    elif source.is_dir():
        pages = import_images(source, panels_dir)
    else:
        raise FileNotFoundError(f"Source not found: {source}")
    
    # Validate
    page_info = validate_pages(pages)
    
    print(f"\n✅ Project [{project_name}] ready!")
    print(f"   Panels directory: {panels_dir}")
    print(f"   Total pages: {len(pages)}")
    print(f"\n📌 To generate a video, run:")
    print(f'   python comic_director.py --project "{project_name}" --story "YOUR STORY DESCRIPTION" --panels "{panels_dir}"')
    
    return panels_dir


# ─── CLI ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Comic Importer — Prepare comics for the video pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python comic_importer.py --source comic.cbz --name "Spider-Man_vs_Venom"
  python comic_importer.py --source comic.pdf --name "Batman_Year_One"
  python comic_importer.py --source ./my_comic_pages/ --name "X-Men_Dark_Phoenix"
  python comic_importer.py --source page1.jpg --name "Single_Page_Test"
        """
    )
    parser.add_argument("--source", type=str, required=True,
                       help="Path to CBZ/CBR/PDF file or directory of images")
    parser.add_argument("--name", type=str, required=True,
                       help="Project name (used for output file naming)")
    parser.add_argument("--dpi", type=int, default=200,
                       help="DPI for PDF conversion (default: 200)")
    
    args = parser.parse_args()
    panels = setup_project(args.source, args.name)

