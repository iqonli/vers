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

// Package vers provides the libiqonlivers client.
package vers

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/big"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"time"
	"unicode/utf8"
)

const SchemaVersion = 1

var DefaultSources = []string{}

var appChars = "abcdefghijklmnopqrstuvwxyz0123456789-._~!$&'()+,;=@"
var reserved = map[string]bool{"con": true, "prn": true, "aux": true, "nul": true, "conin$": true, "conout$": true}
var versionPattern = regexp.MustCompile("^[0-9.+_-]*$")
var dateOnlyPattern = regexp.MustCompile("^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
var dateTimePattern = regexp.MustCompile("^([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(Z|[+-][0-9]{2}:[0-9]{2})$")

func init() {
	for i := 1; i <= 9; i++ {
		reserved[fmt.Sprintf("com%d", i)] = true
		reserved[fmt.Sprintf("lpt%d", i)] = true
	}
}

type Client struct {
	Sources    []string
	Timeout    time.Duration
	HTTPClient *http.Client
}

type Result struct {
	Status     string
	ComparedBy string
	Source     string
	Remote     map[string]interface{}
	Error      string
}

func NewClient(sources []string, timeout time.Duration) *Client {
	if sources == nil {
		sources = DefaultSources
	}
	if timeout <= 0 {
		timeout = 5 * time.Second
	}
	client := &Client{Timeout: timeout, HTTPClient: &http.Client{Timeout: timeout}}
	client.SetSources(sources)
	return client
}

func (c *Client) SetSources(sources []string) {
	clean := make([]string, 0, len(sources))
	for _, source := range sources {
		clean = append(clean, strings.TrimRight(source, "/"))
	}
	c.Sources = clean
}

func (c *Client) AddSources(sources []string) {
	combined := append([]string{}, c.Sources...)
	c.SetSources(append(combined, sources...))
}

func ValidApp(app string) bool {
	if app == "" || app == "." || app == ".." || app == "all" || strings.HasSuffix(app, ".") {
		return false
	}
	for _, r := range app {
		if r > 127 || !strings.ContainsRune(appChars, r) {
			return false
		}
	}
	return !reserved[strings.SplitN(app, ".", 2)[0]]
}

func decode(raw string) (map[string]interface{}, error) {
	dec := json.NewDecoder(strings.NewReader(raw))
	dec.UseNumber()
	var value map[string]interface{}
	if err := dec.Decode(&value); err != nil {
		return nil, err
	}
	if dec.Decode(new(interface{})) != io.EOF {
		return nil, errors.New("trailing JSON data")
	}
	return value, nil
}

func validSchema(v map[string]interface{}) bool {
	n, ok := v["schemaVer"].(json.Number)
	return ok && n.String() == "1"
}

func validateApp(v map[string]interface{}, expected string) error {
	if !validSchema(v) {
		return errors.New("unsupported or missing schemaVer")
	}
	app, ok := v["app"].(string)
	if !ok || !ValidApp(app) || (expected != "" && app != expected) {
		return errors.New("invalid or mismatched app")
	}
	return nil
}

func validateAll(v map[string]interface{}) error {
	if !validSchema(v) {
		return errors.New("unsupported or missing schemaVer")
	}
	apps, ok := v["apps"].(map[string]interface{})
	if !ok {
		return errors.New("invalid all.json")
	}
	for key, item := range apps {
		record, ok := item.(map[string]interface{})
		if !ok {
			return errors.New("invalid app entry")
		}
		app, ok := record["app"].(string)
		if !ok || !ValidApp(key) || app != key {
			return errors.New("invalid app entry")
		}
	}
	return nil
}

func (c *Client) request(rawURL string) (string, error) {
	req, err := http.NewRequest(http.MethodGet, rawURL, nil)
	if err != nil {
		return "", err
	}
	req.Header.Set("Accept", "application/json, text/plain, */*")
	req.Header.Set("Cache-Control", "no-cache")
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return "", fmt.Errorf("HTTP %d", resp.StatusCode)
	}
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return "", err
	}
	if !utf8.Valid(body) {
		return "", errors.New("response is not UTF-8")
	}
	return string(body), nil
}

func (c *Client) fetch(path string, validate func(string) (interface{}, error)) (string, interface{}, string, error) {
	if len(c.Sources) == 0 {
		return "", nil, "", errors.New("no data sources configured")
	}
	var failures []string
	for _, source := range c.Sources {
		raw, err := c.request(source + "/" + strings.TrimLeft(path, "/"))
		if err == nil {
			var value interface{}
			value, err = validate(raw)
			if err == nil {
				return raw, value, source, nil
			}
		}
		failures = append(failures, source+": "+err.Error())
	}
	return "", nil, "", fmt.Errorf("all data sources failed: %s", strings.Join(failures, " | "))
}

func (c *Client) fetchApp(app string, requiredField *string) (string, map[string]interface{}, string, error) {
	if !ValidApp(app) {
		return "", nil, "", errors.New("invalid app identifier")
	}
	raw, value, source, err := c.fetch(app+".json", func(body string) (interface{}, error) {
		v, e := decode(body)
		if e != nil {
			return nil, e
		}
		if e = validateApp(v, app); e != nil {
			return nil, e
		}
		if requiredField != nil {
			if _, ok := v[*requiredField]; !ok {
				return nil, errors.New("field not found")
			}
		}
		return v, nil
	})
	if err != nil {
		return "", nil, "", err
	}
	return raw, value.(map[string]interface{}), source, nil
}

func (c *Client) GetRawApp(app string) (string, error) {
	raw, _, _, err := c.fetchApp(app, nil)
	return raw, err
}
func (c *Client) GetApp(app string) (map[string]interface{}, error) {
	_, value, _, err := c.fetchApp(app, nil)
	return value, err
}
func (c *Client) GetField(app, field string) (interface{}, error) {
	_, value, _, err := c.fetchApp(app, &field)
	if err != nil {
		return nil, err
	}
	return value[field], nil
}
func (c *Client) GetFieldText(app, field string) (string, error) {
	if !ValidApp(app) || field == "" || strings.ContainsAny(field, "/\\") {
		return "", errors.New("invalid app or field name")
	}
	path := app + "/" + url.PathEscape(field) + ".txt"
	raw, _, _, err := c.fetch(path, func(body string) (interface{}, error) { return body, nil })
	return raw, err
}
func (c *Client) GetRawAll() (string, error) {
	raw, _, _, err := c.fetch("all.json", func(body string) (interface{}, error) {
		v, e := decode(body)
		if e == nil {
			e = validateAll(v)
		}
		return v, e
	})
	return raw, err
}
func (c *Client) GetAll() (map[string]interface{}, error) {
	_, value, _, err := c.fetch("all.json", func(body string) (interface{}, error) {
		v, e := decode(body)
		if e == nil {
			e = validateAll(v)
		}
		return v, e
	})
	if err != nil {
		return nil, err
	}
	return value.(map[string]interface{}), nil
}

func decimalCompare(a, b string) int {
	a = strings.TrimLeft(a, "0")
	b = strings.TrimLeft(b, "0")
	if a == "" {
		a = "0"
	}
	if b == "" {
		b = "0"
	}
	if len(a) > len(b) {
		return 1
	}
	if len(a) < len(b) {
		return -1
	}
	if a > b {
		return 1
	}
	if a < b {
		return -1
	}
	return 0
}
func separatorOrder(s string) []rune {
	seen := map[rune]bool{}
	var out []rune
	for _, r := range s {
		if strings.ContainsRune(".+-_", r) && !seen[r] {
			seen[r] = true
			out = append(out, r)
		}
	}
	return out
}
func splitVersion(s string) []string {
	var parts []string
	start := 0
	for i, r := range s {
		if strings.ContainsRune(".+-_", r) {
			parts = append(parts, s[start:i])
			start = i + len(string(r))
		}
	}
	return append(parts, s[start:])
}
func versionCompare(a, b string) (int, bool) {
	if !versionPattern.MatchString(a) || !versionPattern.MatchString(b) {
		return strings.Compare(a, b), true
	}
	oa, ob := separatorOrder(a), separatorOrder(b)
	common := map[rune]bool{}
	for _, r := range oa {
		for _, q := range ob {
			if r == q {
				common[r] = true
			}
		}
	}
	var pa, pb strings.Builder
	for _, r := range oa {
		if common[r] {
			pa.WriteRune(r)
		}
	}
	for _, r := range ob {
		if common[r] {
			pb.WriteRune(r)
		}
	}
	if pa.String() != pb.String() {
		return 0, false
	}
	aa, bb := splitVersion(a), splitVersion(b)
	n := len(aa)
	if len(bb) > n {
		n = len(bb)
	}
	for i := 0; i < n; i++ {
		x, y := "0", "0"
		if i < len(aa) && aa[i] != "" {
			x = aa[i]
		}
		if i < len(bb) && bb[i] != "" {
			y = bb[i]
		}
		if c := decimalCompare(x, y); c != 0 {
			return c, true
		}
	}
	return 0, true
}
func dateValue(value interface{}) (time.Time, bool) {
	s, ok := value.(string)
	if !ok {
		return time.Time{}, false
	}
	if dateOnlyPattern.MatchString(s) {
		t, err := time.Parse("2006-01-02", s)
		return t.UTC(), err == nil
	}
	if !dateTimePattern.MatchString(s) {
		return time.Time{}, false
	}
	zone := s[len(s)-6:]
	if zone[0] == '+' || zone[0] == '-' {
		if zone[1:3] > "23" || zone[4:6] > "59" {
			return time.Time{}, false
		}
	}
	t, err := time.Parse("2006-01-02T15:04:05Z07:00", s)
	if err != nil {
		return time.Time{}, false
	}
	return t.UTC(), true
}
func integerValue(v interface{}) (*big.Int, bool) {
	n, ok := v.(json.Number)
	if !ok || strings.ContainsAny(n.String(), ".eE-") {
		return nil, false
	}
	i, ok := new(big.Int).SetString(n.String(), 10)
	return i, ok && i.Sign() >= 0
}
func CompareVersions(local, remote map[string]interface{}) (int, string, error) {
	for _, field := range []string{"verCode", "verDate", "verName", "verFull"} {
		a, aok := local[field]
		b, bok := remote[field]
		if !aok || !bok {
			continue
		}
		switch field {
		case "verCode":
			ia, oka := integerValue(a)
			ib, okb := integerValue(b)
			if oka && okb {
				return ib.Cmp(ia), field, nil
			}
		case "verDate":
			da, oka := dateValue(a)
			db, okb := dateValue(b)
			if oka && okb {
				if db.After(da) {
					return 1, field, nil
				}
				if db.Before(da) {
					return -1, field, nil
				}
				return 0, field, nil
			}
		default:
			sa, oka := a.(string)
			sb, okb := b.(string)
			if oka && okb {
				if result, valid := versionCompare(sa, sb); valid {
					return -result, field, nil
				}
			}
		}
	}
	return 0, "", errors.New("no comparable version field")
}

func (c *Client) Check(localJSON string) Result {
	local, err := decode(localJSON)
	if err != nil {
		return Result{Status: "ERROR", Error: err.Error()}
	}
	if err = validateApp(local, ""); err != nil {
		return Result{Status: "ERROR", Error: err.Error()}
	}
	_, remote, source, err := c.fetchApp(local["app"].(string), nil)
	if err != nil {
		return Result{Status: "ERROR", Error: err.Error()}
	}
	cmp, field, err := CompareVersions(local, remote)
	if err != nil {
		return Result{Status: "ERROR", Source: source, Remote: remote, Error: err.Error()}
	}
	status := "SAME"
	if cmp > 0 {
		status = "UPDATE"
	} else if cmp < 0 {
		status = "OLDER"
	}
	return Result{Status: status, ComparedBy: field, Source: source, Remote: remote}
}
func (c *Client) CheckBytes(localJSON []byte) Result {
	return c.Check(string(bytes.TrimSpace(localJSON)))
}
