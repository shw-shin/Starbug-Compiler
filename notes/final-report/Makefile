main.pdf: main.tex refs.bib $(wildcard figures/*)
	latexmk -pdf -interaction=nonstopmode main.tex

clean:
	latexmk -C
