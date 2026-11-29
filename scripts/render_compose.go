// Render the SDK-generated Go template against a single UGOS folder selection.
package main

import (
	"log"
	"os"
	"text/template"
)

func main() {
	if len(os.Args) != 3 {
		log.Fatal("usage: render_compose TEMPLATE DATA_PATH")
	}
	tmpl, err := template.ParseFiles(os.Args[1])
	if err != nil {
		log.Fatal(err)
	}
	if err := tmpl.Execute(os.Stdout, map[string][]string{"DATA_PATH": {os.Args[2]}}); err != nil {
		log.Fatal(err)
	}
}
