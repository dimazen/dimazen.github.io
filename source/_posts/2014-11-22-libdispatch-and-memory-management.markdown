---
published: true

titlecase: false
layout: post
title: "libdispatch and Memory Management"
date: 2014-11-22 19:56:32 +0200
comments: true
categories: [Memory, ARC, GCD]
---
`embed`
Plan:
1. A little bit about this post
2. Small history overview
3. Note about ability to be compiled under Obj-C, C and C++
4. Take a look into debuger info
5. ~~Lets go to declaration~~
6. Notes about OOP subclass simulation under C by using typedef union {} \_\_attribute__((transparent_union))
7. Lets play with attributes to see the difference in debuger
8. Tricks they've been used to hide NSObject inheritance (Protocol)
9. Lets look at OS_dispatch_object internals.
10. What about dispatch_retain / dispatch_release ?

# Header H1
 
## Header H2 #


1.  Bird

  This is the second Paragraph
  Therefore

  I'm hightly
2.  R
3.  F

1960\. year

```objc
[send message]
```

{% codeblock lang:objc %}
[send message]
{% endcodeblock %}

[Take a look at link](http://libdispatch.macosforge.org)
