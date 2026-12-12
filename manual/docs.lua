-- Pandoc filter: one docs/*.md chapter -> Typst fragment for manual.typ.
--
-- Run once per chapter with -M chapters="name1 name2 ..." (the manual's
-- chapter list, without .md). It does the following:
--   * labels the chapter heading <ch-NAME>, and prefixes the other
--     auto-ids with the chapter: <ch-NAME--heading> (step headings repeat
--     across chapters and would collide otherwise)
--   * demotes extra H1s, and adds an H1 if the file has none
--   * turns links to other chapters, and #anchor links within a chapter,
--     into internal PDF links; links to docs that aren't in the manual
--     become plain text
--   * replaces via.placeholder.com colour-swatch images with Typst boxes
--   * makes local image paths root-relative and groups runs of photos
--     into a grid via the #photos() helper defined in manual.typ

local stringify = pandoc.utils.stringify

local name = PANDOC_STATE.input_files[1]:match("([^/]+)%.md$")
local in_manual = {}

local function typst_str(s)
  return '"' .. s:gsub('\\', '\\\\'):gsub('"', '\\"') .. '"'
end

local function swatch(src)
  local hex = src:match("via%.placeholder%.com/%d+/(%x+)/")
  if hex then
    return pandoc.RawInline("typst",
      '#box(width: 0.8em, height: 0.8em, radius: 1.5pt, baseline: 0.1em, fill: rgb("#' .. hex .. '"))')
  end
end

-- Usable image file? (path relative to the repo root). Upstream has some
-- missing and some zero-byte images.
local function exists(path)
  local f = io.open(path, "rb")
  if not f then return false end
  local size = f:seek("end")
  f:close()
  return size > 0
end

local function local_image(src)
  if not src:match("^%a+://") and not src:match("^/") then
    return "/docs/" .. src
  end
end

-- A paragraph that is nothing but local images -> #photos(...)
local function photo_block(inlines)
  local paths = {}
  for _, el in ipairs(inlines) do
    if el.t == "Image" then
      local p = local_image(el.src)
      if not p then return nil end
      -- Some photos were never archived; photos() draws a placeholder for none.
      table.insert(paths, exists(p:sub(2)) and typst_str(p) or "none")
    elseif el.t ~= "Space" and el.t ~= "SoftBreak" and el.t ~= "LineBreak" then
      return nil
    end
  end
  if #paths == 0 then return nil end
  return pandoc.RawBlock("typst", "#photos(" .. table.concat(paths, ", ") .. ")")
end

local filter = {
  Image = function(el)
    local s = swatch(el.src)
    if s then return s end
    local p = local_image(el.src)
    if p then el.src = p end
    return el
  end,

  Link = function(el)
    local target, anchor = el.target:match("^([^#]+)%.md(#?.*)$")
    if target then
      if in_manual[target] then
        el.target = "#ch-" .. target .. (anchor ~= "" and ("-" .. anchor:gsub("^#", "-")) or "")
        return el
      end
      return el.content -- not in the manual: keep the text
    end
    local anchor = el.target:match("^#(.+)$")
    if anchor then
      el.target = "#ch-" .. name .. "--" .. anchor
      return el
    end
    if not el.target:match("^%a+:") and not el.target:match("^#") then
      -- Relative link to a non-doc file (e.g. G-code): name it, since a PDF can't open it.
      local out = el.content
      out:insert(pandoc.Space())
      out:insert(pandoc.Str("("))
      out:insert(pandoc.Code("docs/" .. el.target))
      out:insert(pandoc.Str(")"))
      return out
    end
    return el
  end,
}

function Pandoc(doc)
  for n in stringify(doc.meta.chapters or ""):gmatch("%S+") do
    in_manual[n] = true
  end

  -- Paragraphs of only photos become grids (before Image rewrites paths).
  doc.blocks = doc.blocks:walk({
    Para = function(el) return photo_block(el.content) end,
    Plain = function(el) return photo_block(el.content) end,
  })
  doc = doc:walk(filter)

  -- Headings: exactly one H1, labelled <ch-NAME>; others <ch-NAME--id>.
  local seen_h1 = false
  doc.blocks = doc.blocks:walk({
    Header = function(h)
      if h.level == 1 and not seen_h1 then
        seen_h1 = true
        h.identifier = "ch-" .. name
      else
        if h.level == 1 then h.level = 2 end
        if h.identifier ~= "" then h.identifier = "ch-" .. name .. "--" .. h.identifier end
      end
      return h
    end,
  })
  doc.blocks:insert(1, pandoc.RawBlock("typst", '#import "/manual/lib.typ": photos'))
  if not seen_h1 then
    local title = (doc.meta.title and stringify(doc.meta.title)) or name:gsub("_", " ")
    doc.blocks:insert(2, pandoc.Header(1, title, pandoc.Attr("ch-" .. name)))
  end
  return doc
end
