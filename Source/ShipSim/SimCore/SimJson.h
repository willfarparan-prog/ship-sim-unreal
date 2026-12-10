// A small JSON reader, enough for the data files (no Unreal, no libraries).
#pragma once

#include <cstdlib>
#include <string>
#include <vector>

namespace ss
{
struct Json
{
	enum class Type { Null, Bool, Num, Str, Arr, Obj };
	Type type = Type::Null;
	bool b = false;
	double n = 0;
	std::string s;
	std::vector<Json> items;        // array items, or object values
	std::vector<std::string> keys;  // object keys, beside items

	static const Json& None() { static const Json none; return none; }
	bool IsNull() const { return type == Type::Null; }
	const Json& operator[](const char* key) const
	{
		for (size_t i = 0; i < keys.size(); i++)
			if (keys[i] == key) return items[i];
		return None();
	}
	const Json& At(size_t i) const { return i < items.size() ? items[i] : None(); }
	size_t Size() const { return items.size(); }
	double Num(double def = 0) const { return type == Type::Num ? n : (type == Type::Bool ? (b ? 1 : 0) : def); }
	bool Truthy() const { return type == Type::Bool ? b : (type == Type::Num ? n != 0 : type != Type::Null); }
	std::string Str(const std::string& def = std::string()) const { return type == Type::Str ? s : def; }

	static bool Parse(const std::string& text, Json& out)
	{
		const char* p = text.c_str();
		return ParseValue(p, out, 0);
	}

private:
	static void Skip(const char*& p)
	{
		while (*p == ' ' || *p == '\n' || *p == '\r' || *p == '\t') p++;
	}
	static bool ParseString(const char*& p, std::string& out)
	{
		if (*p != '"') return false;
		p++;
		while (*p && *p != '"')
		{
			if (*p != '\\') { out += *p++; continue; }
			p++;
			switch (*p)
			{
			case 'n': out += '\n'; break;
			case 't': out += '\t'; break;
			case 'r': out += '\r'; break;
			case 'u':
			{
				char hex[5] = {p[1], p[2], p[3], p[4], 0};
				const unsigned cp = static_cast<unsigned>(std::strtoul(hex, nullptr, 16));
				p += 4;
				if (cp < 0x80) out += static_cast<char>(cp);
				else if (cp < 0x800) { out += static_cast<char>(0xC0 | (cp >> 6)); out += static_cast<char>(0x80 | (cp & 63)); }
				else { out += static_cast<char>(0xE0 | (cp >> 12)); out += static_cast<char>(0x80 | ((cp >> 6) & 63)); out += static_cast<char>(0x80 | (cp & 63)); }
				break;
			}
			default: out += *p;
			}
			p++;
		}
		if (*p != '"') return false;
		p++;
		return true;
	}
	static bool ParseValue(const char*& p, Json& out, int depth)
	{
		if (depth > 32) return false;
		Skip(p);
		if (*p == '{' || *p == '[')
		{
			const bool obj = *p == '{';
			const char end = obj ? '}' : ']';
			out.type = obj ? Type::Obj : Type::Arr;
			p++;
			Skip(p);
			while (*p && *p != end)
			{
				if (obj)
				{
					std::string key;
					if (!ParseString(p, key)) return false;
					Skip(p);
					if (*p++ != ':') return false;
					out.keys.push_back(key);
				}
				out.items.emplace_back();
				if (!ParseValue(p, out.items.back(), depth + 1)) return false;
				Skip(p);
				if (*p == ',') { p++; Skip(p); }
				else if (*p != end) return false;
			}
			if (*p != end) return false;
			p++;
			return true;
		}
		if (*p == '"') { out.type = Type::Str; return ParseString(p, out.s); }
		if (p[0] == 't' && p[1] == 'r') { out.type = Type::Bool; out.b = true; p += 4; return true; }
		if (p[0] == 'f' && p[1] == 'a') { out.type = Type::Bool; out.b = false; p += 5; return true; }
		if (p[0] == 'n' && p[1] == 'u') { out.type = Type::Null; p += 4; return true; }
		char* stop = nullptr;
		out.n = std::strtod(p, &stop);
		if (stop == p) return false;
		out.type = Type::Num;
		p = stop;
		return true;
	}
};
} // namespace ss
