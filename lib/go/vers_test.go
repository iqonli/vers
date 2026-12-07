/*
MIT License

Copyright (c) 2026 IQ Online Studio

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// by IQ Online Studio, github.com/iqonli/vers

package vers

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"reflect"
	"strings"
	"testing"
	"time"
)

const remoteJSON = `{"schemaVer":1,"app":"demo","name":"Demo App","verCode":2,"verDate":"2026-12-07","verName":"1.2-3+4_5","verFull":"1.10.0_2","note":"from-json"}`

func testServer() *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/bad/demo.json":
			w.Write([]byte(`{"schemaVer":999,"app":"demo"}`))
		case "/bad/vers.json":
			w.Write([]byte(`{"schemaVer":999,"apps":{}}`))
		case "/demo.json":
			w.Write([]byte(remoteJSON))
		case "/vers.json":
			w.Write([]byte(`{"schemaVer":1,"apps":{"demo":{"app":"demo","name":"Demo App","verCode":2}}}`))
		case "/demo/note.txt":
			w.Write([]byte("plain text; not JSON\n"))
		case "/demo/empty.txt":
		case "/demo/name.txt":
			w.Write([]byte("Demo App TXT\n"))
		default:
			http.NotFound(w, r)
		}
	}))
}

func TestClientEndToEnd(t *testing.T) {
	server := testServer()
	defer server.Close()
	c := NewClient([]string{server.URL + "/bad", server.URL}, 2*time.Second)
	if _, err := c.GetRawApp("demo"); err != nil {
		t.Fatal(err)
	}
	app, err := c.GetApp("demo")
	if err != nil || app["name"] != "Demo App" {
		t.Fatalf("GetApp: %v %v", app, err)
	}
	field, err := c.GetField("demo", "note")
	if err != nil || field != "from-json" {
		t.Fatalf("GetField: %v %v", field, err)
	}
	text, err := c.GetFieldText("demo", "note")
	if err != nil || text != "plain text; not JSON\n" {
		t.Fatalf("GetFieldText: %q %v", text, err)
	}
	empty, err := c.GetFieldText("demo", "empty")
	if err != nil || empty != "" {
		t.Fatalf("empty TXT: %q %v", empty, err)
	}
	all, err := c.GetAll()
	if err != nil || all["apps"] == nil {
		t.Fatalf("GetAll: %v %v", all, err)
	}
	if _, err = c.GetRawAll(); err != nil {
		t.Fatal(err)
	}

	local := `{"schemaVer":1,"app":"demo","verCode":1,"verDate":"1900-01-01","verFull":"0"}`
	result := c.Check(local)
	if result.Status != "UPDATE" || result.ComparedBy != "verCode" {
		t.Fatalf("priority: %+v", result)
	}
	result = c.Check(`{"schemaVer":1,"app":"demo","verCode":3}`)
	if result.Status != "OLDER" {
		t.Fatalf("older: %+v", result)
	}
	result = c.Check(`{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"invalid","verName":"1.2+3-4_5","verFull":"1.9.0_1"}`)
	if result.Status != "UPDATE" || result.ComparedBy != "verFull" {
		t.Fatalf("fallback: %+v", result)
	}
	result = c.Check(`{"schemaVer":1,"app":"demo","verCode":-1,"verDate":"2026-12-07T01:00:00+01:00"}`)
	if result.Status != "SAME" || result.ComparedBy != "verDate" {
		t.Fatalf("date: %+v", result)
	}
	result = c.Check(`{"schemaVer":1,"app":"demo"}`)
	if result.Status != "ERROR" || result.Source != server.URL {
		t.Fatalf("incomparable: %+v", result)
	}
	if ValidApp("../demo") {
		t.Fatal("accepted traversal app")
	}
}

func TestSharedConformance(t *testing.T) {
	raw, err := os.ReadFile("../../tests/conformance.json")
	if err != nil {
		t.Fatal(err)
	}
	var cases []struct {
		Name   string
		Local  json.RawMessage
		Remote json.RawMessage
		Status string
		Field  *string
	}
	if err := json.Unmarshal(raw, &cases); err != nil {
		t.Fatal(err)
	}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var i int
		if _, err := fmt.Sscanf(r.URL.Path, "/case/%d/demo.json", &i); err != nil {
			http.NotFound(w, r)
			return
		}
		w.Write(cases[i].Remote)
	}))
	defer server.Close()
	for i, c := range cases {
		t.Run(c.Name, func(t *testing.T) {
			source := fmt.Sprintf("%s/case/%d", server.URL, i)
			got := NewClient([]string{source, server.URL}, time.Second).Check(string(c.Local))
			field := ""
			if c.Field != nil {
				field = *c.Field
			}
			if got.Status != c.Status || got.ComparedBy != field || got.Source != source {
				t.Fatalf("%+v expected %s/%s", got, c.Status, field)
			}
		})
	}
}

func TestTransportConformance(t *testing.T) {
	raw, err := os.ReadFile("../../tests/transport.json")
	if err != nil {
		t.Fatal(err)
	}
	var cases []struct {
		Name, App, All string
		Status         int
	}
	if err := json.Unmarshal(raw, &cases); err != nil {
		t.Fatal(err)
	}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var i int
		if _, err := fmt.Sscanf(r.URL.Path, "/transport/%d/", &i); err != nil {
			if r.URL.Path == "/demo.json" {
				w.Write([]byte(remoteJSON))
				return
			}
			if r.URL.Path == "/vers.json" {
				w.Write([]byte(`{"schemaVer":1,"apps":{"demo":{"app":"demo","verCode":2}}}`))
				return
			}
			http.NotFound(w, r)
			return
		}
		c := cases[i]
		w.WriteHeader(c.Status)
		if strings.HasSuffix(r.URL.Path, "vers.json") {
			w.Write([]byte(c.All))
		} else {
			w.Write([]byte(c.App))
		}
	}))
	defer server.Close()
	for i, c := range cases {
		t.Run(c.Name, func(t *testing.T) {
			tested := NewClient([]string{fmt.Sprintf("%s/transport/%d", server.URL, i), server.URL}, time.Second)
			if _, err := tested.GetApp("demo"); err != nil {
				t.Fatal(err)
			}
			if _, err := tested.GetAll(); err != nil {
				t.Fatal(err)
			}
		})
	}
}

func TestFieldTypesAndFallback(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if strings.HasPrefix(r.URL.Path, "/missing/") {
			w.Write([]byte(`{"schemaVer":1,"app":"demo"}`))
			return
		}
		w.Write([]byte(`{"schemaVer":1,"app":"demo","":"empty-key","flag":false,"nil":null,"list":[false,null,{"a":1}]}`))
	}))
	defer server.Close()
	c := NewClient([]string{server.URL + "/missing", server.URL}, time.Second)
	for key, want := range map[string]interface{}{"": "empty-key", "flag": false, "nil": nil, "list": []interface{}{false, nil, map[string]interface{}{"a": json.Number("1")}}} {
		got, err := c.GetField("demo", key)
		if err != nil || !reflect.DeepEqual(got, want) {
			t.Fatalf("%q: %v %v", key, got, err)
		}
	}
}

func TestSharedIdentifiers(t *testing.T) {
	raw, err := os.ReadFile("../../tests/identifiers.json")
	if err != nil {
		t.Fatal(err)
	}
	var ids struct{ Valid, Invalid []string }
	if err := json.Unmarshal(raw, &ids); err != nil {
		t.Fatal(err)
	}
	for _, id := range ids.Valid {
		if !ValidApp(id) {
			t.Errorf("valid id %q", id)
		}
	}
	for _, id := range ids.Invalid {
		if ValidApp(id) {
			t.Errorf("invalid id %q", id)
		}
	}
}

func TestSourceConfiguration(t *testing.T) {
	c := NewClient(nil, time.Second)
	if len(c.Sources) != 0 {
		t.Fatal("defaults must be empty")
	}
	if c.Check(`{"schemaVer":1,"app":"demo","verCode":1}`).Status != "ERROR" {
		t.Fatal("empty source check")
	}
	server := testServer()
	defer server.Close()
	values := []string{server.URL + "/bad/"}
	c.SetSources(values)
	values[0] = "modified"
	c.AddSources([]string{server.URL + "/"})
	c.AddSources(nil)
	if !reflect.DeepEqual(c.Sources, []string{server.URL + "/bad", server.URL}) {
		t.Fatal(c.Sources)
	}
	if _, err := c.GetApp("demo"); err != nil {
		t.Fatal(err)
	}
	c.SetSources([]string{})
	if _, err := c.GetApp("demo"); err == nil || err.Error() != "no data sources configured" {
		t.Fatal(err)
	}
	if len(NewClient(nil, time.Second).Sources) != 0 {
		t.Fatal("client state leaked")
	}
}
