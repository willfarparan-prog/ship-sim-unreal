// A small anti-aliased 2D canvas, for the instrument screens: shapes go into
// an image, words into a list for whoever shows the image (Unreal draws them
// with its own font). Drawing units, angles and blending follow the browser's
// canvas, so the screens can be ported line for line and compared with it.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace ss
{
struct Colour { float r = 0, g = 0, b = 0, a = 1; };  // 0..1, sRGB as in CSS
/** 0xrrggbb, with an opacity. */
Colour Rgb(uint32_t hex, double a = 1);

struct P2 { double x = 0, y = 0; };

struct Label
{
	std::string text;
	double x = 0, y = 0, size = 10;  // the middle line of the letters
	Colour colour;
	int align = 0;                   // -1 starts at x, 0 centred, 1 ends at x
	bool bold = false;
	double angle = 0;                // radians, clockwise
	bool mono = false;               // a fixed-pitch font (figures on the displays)
	bool italic = false;
	bool outline = false;            // a dark edge, to read over the chart
};

/** A colour stop of a gradient: at 0..1 along it. */
struct Stop { double at = 0; Colour colour; };

class Picture
{
public:
	int pw = 0, ph = 0;               // pixels
	double w = 0, h = 0, scale = 1;   // drawing units, and pixels to a unit
	std::vector<uint8_t> bgra;        // straight alpha
	std::vector<Label> labels;

	/** A clear sheet. */
	void Begin(double width, double height, double pixelsPerUnit);
	/** Draw only inside this circle, until NoClip. */
	void ClipCircle(double cx, double cy, double r);
	void NoClip() { clip = false; }

	void Fill(const std::vector<P2>& pts, Colour c);
	/** Filled with a linear gradient from a to b, as the canvas's createLinearGradient. */
	void FillLinear(const std::vector<P2>& pts, P2 a, P2 b, const std::vector<Stop>& stops);
	/** With rounded ends. */
	void Stroke(const std::vector<P2>& pts, double width, Colour c, bool closed = false);
	/** Several lines as one stroke: where they cross, the colour is not doubled. */
	void Strokes(const std::vector<std::vector<P2>>& lines, double width, Colour c);
	/** A sweep's afterglow: nothing at a0, rising to the full colour at a1. */
	void Glow(double cx, double cy, double r, double a0, double a1, Colour c);
	void Line(double ax, double ay, double bx, double by, double width, Colour c);
	void Dashed(const std::vector<P2>& pts, double width, Colour c, double on, double off);
	void Rect(double x, double y, double width, double height, Colour c);
	void Disc(double cx, double cy, double r, Colour c);
	void Ring(double cx, double cy, double r, double width, Colour c);
	/** As the canvas has it: angle 0 along +x, growing clockwise. */
	void Arc(double cx, double cy, double r, double a0, double a1, double width, Colour c);
	void Sector(double cx, double cy, double r, double a0, double a1, Colour c);
	void Ellipse(double cx, double cy, double rx, double ry, double rotation, Colour c);
	void Text(const std::string& s, double x, double y, double size, Colour c, int align = 0, bool bold = true, double angle = 0);

	static std::vector<P2> ArcPoints(double cx, double cy, double r, double a0, double a1, double scale);

private:
	std::vector<float> cover;   // how much of each pixel the shape in hand covers
	int x0 = 0, y0 = 0, x1 = 0, y1 = 0;  // the pixels that shape touched
	bool clip = false;
	double ccx = 0, ccy = 0, cr = 0;
	std::vector<std::vector<size_t>> rows;  // Fill's edges by pixel row

	void Mark(const std::vector<P2>& pts, double width, bool closed);
	/** How much of each pixel a polygon covers, into `cover`. */
	void Cover(const std::vector<P2>& pts);
	void Touch(int ax, int ay, int bx, int by);
	/** Lay the covered pixels down in this colour. */
	void Ink(Colour c);
	/** The same, with a colour that changes from pixel to pixel. */
	template <class F> void InkWith(F colourAt);
	void Put(size_t i, Colour c, float amount);
};
} // namespace ss
